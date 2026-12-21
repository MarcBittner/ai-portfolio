"""Order-to-ledger posting: idempotency, bounded retry, reconciliation."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
from dataclasses import dataclass, field

TAX_RATE_BP = 825  # basis points; integer cents everywhere, no floats
MAX_ATTEMPTS = 4


class Conflict(Exception):
    """Same idempotency key reused with a different payload."""


class DownstreamError(Exception):
    pass


@dataclass
class Downstream:
    """Stand-in for an ERP: fails the next `fail_next` calls, then accepts."""

    fail_next: int = 0
    accepted: list[str] = field(default_factory=list)

    def push(self, order_id: str) -> None:
        if self.fail_next > 0:
            self.fail_next -= 1
            raise DownstreamError("ERP returned 503")
        if order_id not in self.accepted:
            self.accepted.append(order_id)


def split_amount(subtotal_cents: int) -> dict[str, int]:
    tax = (subtotal_cents * TAX_RATE_BP + 5000) // 10000
    return {"subtotal": subtotal_cents, "tax": tax, "total": subtotal_cents + tax}


def payload_hash(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]


SCHEMA = """
CREATE TABLE orders(order_id TEXT PRIMARY KEY, customer TEXT, subtotal INTEGER, tax INTEGER, total INTEGER, status TEXT, attempts INTEGER);
CREATE TABLE entries(id INTEGER PRIMARY KEY AUTOINCREMENT, order_id TEXT, account TEXT, debit INTEGER, credit INTEGER);
CREATE TABLE idem(key TEXT PRIMARY KEY, hash TEXT, response TEXT);
"""


class Service:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.executescript(SCHEMA)
        self.erp = Downstream()
        self.log: list[str] = []

    def submit(self, key: str, order: dict) -> dict:
        with self.lock:
            h = payload_hash(order)
            row = self.db.execute("SELECT hash, response FROM idem WHERE key=?", (key,)).fetchone()
            if row:
                if row[0] != h:
                    raise Conflict(f"key {key!r} was already used with a different payload")
                self.log.append(f"{key}: replay, stored response returned, nothing posted twice")
                return {**json.loads(row[1]), "replayed": True}
            resp = self._post(order)
            self.db.execute("INSERT INTO idem VALUES(?,?,?)", (key, h, json.dumps(resp)))
            self.db.commit()
            return {**resp, "replayed": False}

    def _post(self, order: dict) -> dict:
        oid = order["order_id"]
        if self.db.execute("SELECT 1 FROM orders WHERE order_id=?", (oid,)).fetchone():
            raise Conflict(f"order {oid!r} already exists under another key")
        amt = split_amount(order["subtotal_cents"])
        attempts, status = 0, "failed"
        for attempts in range(1, MAX_ATTEMPTS + 1):
            try:
                self.erp.push(oid)
                status = "posted"
                break
            except DownstreamError as e:
                self.log.append(f"{oid}: attempt {attempts} failed ({e})")
        if status == "posted":
            self.db.executemany(
                "INSERT INTO entries(order_id, account, debit, credit) VALUES(?,?,?,?)",
                [
                    (oid, "receivable", amt["total"], 0),
                    (oid, "revenue", 0, amt["subtotal"]),
                    (oid, "sales_tax_payable", 0, amt["tax"]),
                ],
            )
            self.log.append(f"{oid}: posted after {attempts} attempt(s)")
        self.db.execute(
            "INSERT INTO orders VALUES(?,?,?,?,?,?,?)",
            (oid, order["customer"], amt["subtotal"], amt["tax"], amt["total"], status, attempts),
        )
        return {"order_id": oid, "status": status, "attempts": attempts, **amt}

    def retry_failed(self) -> list[str]:
        with self.lock:
            fixed = []
            for (oid,) in self.db.execute("SELECT order_id FROM orders WHERE status='failed'").fetchall():
                try:
                    self.erp.push(oid)
                except DownstreamError:
                    continue
                o = self.db.execute("SELECT subtotal, tax, total FROM orders WHERE order_id=?", (oid,)).fetchone()
                self.db.executemany(
                    "INSERT INTO entries(order_id, account, debit, credit) VALUES(?,?,?,?)",
                    [(oid, "receivable", o[2], 0), (oid, "revenue", 0, o[0]), (oid, "sales_tax_payable", 0, o[1])],
                )
                self.db.execute("UPDATE orders SET status='posted' WHERE order_id=?", (oid,))
                fixed.append(oid)
            self.db.commit()
            return fixed

    def tamper(self, order_id: str) -> bool:
        with self.lock:
            cur = self.db.execute(
                "UPDATE entries SET credit=credit-100 WHERE order_id=? AND account='revenue'", (order_id,)
            )
            self.db.commit()
            return cur.rowcount > 0

    def reconcile(self, repair: bool = False) -> list[dict]:
        with self.lock:
            issues = []
            for oid, status, sub, tax, total in self.db.execute(
                "SELECT order_id, status, subtotal, tax, total FROM orders"
            ).fetchall():
                sums = {
                    a: (d, c)
                    for a, d, c in self.db.execute(
                        "SELECT account, SUM(debit), SUM(credit) FROM entries WHERE order_id=? GROUP BY account", (oid,)
                    )
                }
                if status == "posted":
                    want = {"receivable": (total, 0), "revenue": (0, sub), "sales_tax_payable": (0, tax)}
                    for acct, (d, c) in want.items():
                        got = sums.get(acct, (0, 0))
                        if got != (d, c):
                            issues.append({"order_id": oid, "account": acct, "expected": [d, c], "found": list(got)})
                            if repair:
                                self.db.execute("DELETE FROM entries WHERE order_id=? AND account=?", (oid, acct))
                                self.db.execute(
                                    "INSERT INTO entries(order_id, account, debit, credit) VALUES(?,?,?,?)",
                                    (oid, acct, d, c),
                                )
                elif sums:
                    issues.append({"order_id": oid, "account": "*", "expected": "no entries", "found": "entries"})
            self.db.commit()
            return issues

    def orders(self) -> list[dict]:
        cur = self.db.execute("SELECT * FROM orders ORDER BY rowid")
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]

    def entries(self) -> list[dict]:
        cur = self.db.execute("SELECT order_id, account, debit, credit FROM entries ORDER BY id")
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r, strict=True)) for r in cur.fetchall()]

    def trial_balance(self) -> dict:
        d, c = self.db.execute("SELECT COALESCE(SUM(debit),0), COALESCE(SUM(credit),0) FROM entries").fetchone()
        return {"debits": d, "credits": c, "balanced": d == c}
