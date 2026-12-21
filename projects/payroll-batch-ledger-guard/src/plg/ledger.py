"""Double-entry ledger for payroll payments on SQLite. Every state change is one transaction."""
from __future__ import annotations

import hashlib
import sqlite3
import threading
from dataclasses import dataclass

from . import nacha

LEGAL = {
    "PENDING": {"SETTLED", "RETURNED"},
    "SETTLED": {"RETURNED"},
    "RETURNED": set(),
}
RETURN_CODES = {"R01": "Insufficient funds", "R02": "Account closed", "R03": "No account / unable to locate", "R04": "Invalid account number"}

SCHEMA = """
CREATE TABLE payments(id INTEGER PRIMARY KEY, batch_id INTEGER NOT NULL, trace TEXT UNIQUE NOT NULL, routing TEXT NOT NULL,
  account TEXT NOT NULL, name TEXT NOT NULL, amount_cents INTEGER NOT NULL CHECK(amount_cents > 0),
  status TEXT NOT NULL CHECK(status IN ('PENDING','SETTLED','RETURNED')), return_code TEXT);
CREATE TABLE batches(id INTEGER PRIMARY KEY, idem_key TEXT UNIQUE NOT NULL, body_sha TEXT NOT NULL, total_cents INTEGER NOT NULL);
CREATE TABLE journal(id INTEGER PRIMARY KEY, payment_id INTEGER NOT NULL, account TEXT NOT NULL, cents INTEGER NOT NULL, memo TEXT NOT NULL);
"""


class Rejected(Exception):
    def __init__(self, issues: list[nacha.Issue]):
        self.issues = issues
        super().__init__("batch rejected")


class Conflict(Exception):
    pass


class IllegalTransition(Exception):
    pass


@dataclass
class Submitted:
    batch_id: int
    replayed: bool
    payments: int
    total_cents: int


class Ledger:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def _post(self, pid: int, legs: list[tuple[str, int]], memo: str) -> None:
        assert sum(c for _, c in legs) == 0
        for acct, cents in legs:
            self.db.execute("INSERT INTO journal(payment_id,account,cents,memo) VALUES(?,?,?,?)", (pid, acct, cents, memo))

    def submit(self, text: str, idem_key: str) -> Submitted:
        sha = hashlib.sha256(text.encode()).hexdigest()
        with self.lock:
            prior = self.db.execute("SELECT * FROM batches WHERE idem_key=?", (idem_key,)).fetchone()
            if prior:
                if prior["body_sha"] != sha:
                    raise Conflict("idempotency key already used with a different file")
                n = self.db.execute("SELECT COUNT(*) FROM payments WHERE batch_id=?", (prior["id"],)).fetchone()[0]
                return Submitted(prior["id"], True, n, prior["total_cents"])
            entries, issues = nacha.parse(text)
            if issues:
                raise Rejected(issues)
            self.db.execute("BEGIN")
            try:
                total = sum(e.amount_cents for e in entries)
                cur = self.db.execute("INSERT INTO batches(idem_key,body_sha,total_cents) VALUES(?,?,?)", (idem_key, sha, total))
                bid = cur.lastrowid
                for e in entries:
                    c = self.db.execute(
                        "INSERT INTO payments(batch_id,trace,routing,account,name,amount_cents,status) VALUES(?,?,?,?,?,?,'PENDING')",
                        (bid, e.trace, e.routing, e.account, e.name, e.amount_cents),
                    )
                    self._post(c.lastrowid, [("employer_funding", -e.amount_cents), ("in_transit", e.amount_cents)], "originated")
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise
            return Submitted(bid, False, len(entries), total)

    def _transition(self, pid: int, to: str, code: str | None, legs: list[tuple[str, int]], memo: str) -> None:
        with self.lock:
            row = self.db.execute("SELECT * FROM payments WHERE id=?", (pid,)).fetchone()
            if row is None:
                raise KeyError(pid)
            if to not in LEGAL[row["status"]]:
                raise IllegalTransition(f"{row['status']} -> {to} is not allowed")
            self.db.execute("BEGIN")
            try:
                self.db.execute("UPDATE payments SET status=?, return_code=? WHERE id=?", (to, code, pid))
                self._post(pid, [(a, c * row["amount_cents"]) for a, c in legs], memo)
                self.db.execute("COMMIT")
            except Exception:
                self.db.execute("ROLLBACK")
                raise

    def settle(self, pid: int) -> None:
        self._transition(pid, "SETTLED", None, [("in_transit", -1), ("employee_paid", 1)], "settled")

    def return_payment(self, pid: int, code: str) -> None:
        if code not in RETURN_CODES:
            raise ValueError(f"unknown return code {code}")
        with self.lock:
            row = self.db.execute("SELECT status FROM payments WHERE id=?", (pid,)).fetchone()
        if row is None:
            raise KeyError(pid)
        src = "employee_paid" if row["status"] == "SETTLED" else "in_transit"
        self._transition(pid, "RETURNED", code, [(src, -1), ("employer_funding", 1)], f"returned {code}")

    def payments(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM payments ORDER BY id")]

    def balances(self) -> dict[str, int]:
        return {r["account"]: r["acct_cents"] for r in self.db.execute("SELECT account, SUM(cents) acct_cents FROM journal GROUP BY account")}

    def journal(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("SELECT * FROM journal ORDER BY id")]

    def check_invariants(self) -> list[dict]:
        return check_invariants(self.db)


def check_invariants(db: sqlite3.Connection) -> list[dict]:
    """Each check returns ok plus detail; the set is what an on-call engineer would trust after an incident."""
    out = []
    net = db.execute("SELECT COALESCE(SUM(cents),0) FROM journal").fetchone()[0]
    out.append({"name": "journal nets to zero", "ok": net == 0, "detail": f"net {net} cents"})
    unbalanced = db.execute("SELECT payment_id, memo, SUM(cents) s FROM journal GROUP BY payment_id, memo HAVING s != 0").fetchall()
    out.append({"name": "every posting balances", "ok": not unbalanced, "detail": f"{len(unbalanced)} unbalanced postings"})
    bad = []
    for p in db.execute("SELECT * FROM payments"):
        bal = {r["account"]: r["c"] for r in db.execute("SELECT account, SUM(cents) c FROM journal WHERE payment_id=? GROUP BY account", (p["id"],))}
        amt = p["amount_cents"]
        want = {"PENDING": {"in_transit": amt, "employer_funding": -amt},
                "SETTLED": {"employee_paid": amt, "employer_funding": -amt},
                "RETURNED": {}}[p["status"]]
        got = {k: v for k, v in bal.items() if v != 0}
        if got != want:
            bad.append(p["id"])
    out.append({"name": "each payment's ledger position matches its status", "ok": not bad, "detail": f"mismatched payments: {bad}"})
    bt = db.execute("SELECT b.id FROM batches b WHERE b.total_cents != (SELECT COALESCE(SUM(amount_cents),0) FROM payments WHERE batch_id=b.id)").fetchall()
    out.append({"name": "batch totals equal payment sums", "ok": not bt, "detail": f"{len(bt)} batches differ"})
    return out


def corrupted_copy(ledger: Ledger, kind: str) -> list[dict]:
    """Run the invariant suite against a deliberately broken copy, to show the checks can fail."""
    dst = sqlite3.connect(":memory:")
    dst.row_factory = sqlite3.Row
    ledger.db.backup(dst)
    if kind == "drop_leg":
        dst.execute("DELETE FROM journal WHERE id=(SELECT MAX(id) FROM journal)")
    elif kind == "edit_amount":
        dst.execute("UPDATE payments SET amount_cents=amount_cents+1 WHERE id=(SELECT MIN(id) FROM payments)")
    elif kind == "silent_status":
        dst.execute("UPDATE payments SET status='SETTLED' WHERE status='PENDING'")
    else:
        raise ValueError(kind)
    return check_invariants(dst)


def sample_entries() -> list[nacha.Entry]:
    rows = [("09100001", "100200301", 184250, "A OKAFOR"), ("02100002", "55512347", 231000, "M LINDQVIST"), ("12100002", "88001122", 99875, "J TANAKA")]
    return [nacha.Entry(nacha.with_check_digit(r), a, c, n, f"09100001{i:07d}") for i, (r, a, c, n) in enumerate(rows, 1)]


__all__ = ["Ledger", "Rejected", "Conflict", "IllegalTransition", "RETURN_CODES"]
