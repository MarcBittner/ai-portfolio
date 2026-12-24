"""Pay balances and instant payouts on an append-only double-entry ledger, with a simulated bank/card partner."""

import hashlib
import hmac
import json
import sqlite3
import threading
from contextlib import contextmanager

SECRET = b"demo-webhook-secret"
EMPLOYER, IN_FLIGHT, PAID_OUT = "employer_funding", "in_flight", "paid_out"
BEHAVIOURS = ("ok", "timeout_after_paying", "duplicate_webhook", "out_of_order", "lost_webhook", "declined")
STEPS = ("invited", "w2_enrolled", "identity_verified", "card_active")
# A status only moves forward: a late "processing" must not reopen a settled payout.
ALLOWED = {
    "reserved": {"sent", "unknown", "settled", "failed"},
    "sent": {"settled", "failed"},
    "unknown": {"sent", "settled", "failed"},
    "settled": {"returned"},
    "failed": set(),
    "returned": set(),
}

SCHEMA = """
CREATE TABLE workers(id TEXT PRIMARY KEY, name TEXT, step TEXT);
CREATE TABLE entries(id INTEGER PRIMARY KEY, ref TEXT, kind TEXT, src TEXT, dst TEXT,
  cents INTEGER CHECK(cents > 0), UNIQUE(ref, kind));
CREATE TABLE payouts(id TEXT PRIMARY KEY, worker TEXT, cents INTEGER, rail TEXT, idem_key TEXT UNIQUE,
  fingerprint TEXT, state TEXT, behaviour TEXT);
CREATE TABLE audit(id INTEGER PRIMARY KEY, payout TEXT, source TEXT, note TEXT);
CREATE TABLE partner(ref TEXT PRIMARY KEY, cents INTEGER, status TEXT);
CREATE TABLE seen_events(event_id TEXT PRIMARY KEY);
CREATE TRIGGER entries_no_update BEFORE UPDATE ON entries BEGIN SELECT RAISE(ABORT, 'ledger is append only'); END;
"""

SHIFTS = (
    ("w1", "Ana R.", "card_active", (("s101", 9600), ("s102", 8450))),
    ("w2", "Dwayne K.", "card_active", (("s103", 11200),)),
    ("w3", "Mei L.", "identity_verified", (("s104", 7800), ("s105", 6900))),
    ("w4", "Jordan P.", "invited", (("s106", 10400),)),
)


class Rejected(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status


def sign(body: bytes) -> str:
    return hmac.new(SECRET, body, hashlib.sha256).hexdigest()


class Ledger:
    def __init__(self):
        self.lock = threading.RLock()
        self.reset()

    def reset(self):
        with self.lock:
            self.db = sqlite3.connect(":memory:", check_same_thread=False)
            self.db.row_factory = sqlite3.Row
            self.db.executescript(SCHEMA)
            with self.tx():
                for wid, name, step, shifts in SHIFTS:
                    self.db.execute("INSERT INTO workers VALUES(?,?,?)", (wid, name, step))
                    for shift, cents in shifts:
                        self.post(shift, "shift_approved", EMPLOYER, wid, cents)

    @contextmanager
    def tx(self):
        with self.lock, self.db:
            yield

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def rows(self, sql, *args):
        return [dict(r) for r in self.db.execute(sql, args)]

    def post(self, ref, kind, src, dst, cents):
        self.db.execute("INSERT INTO entries(ref,kind,src,dst,cents) VALUES(?,?,?,?,?)", (ref, kind, src, dst, cents))

    def balance(self, account):
        return self.one(
            "SELECT COALESCE(SUM(CASE WHEN dst=? THEN cents ELSE -cents END),0) FROM entries WHERE ? IN (src,dst)",
            account,
            account,
        )[0]

    def note(self, payout, source, text):
        self.db.execute("INSERT INTO audit(payout,source,note) VALUES(?,?,?)", (payout, source, text))

    def payout(self, pid):
        row = self.one("SELECT * FROM payouts WHERE id=?", pid)
        if not row:
            raise Rejected("unknown payout", 404)
        return dict(row)

    def advance_onboarding(self, wid):
        with self.tx():
            row = self.one("SELECT step FROM workers WHERE id=?", wid)
            if not row:
                raise Rejected("unknown worker", 404)
            i = STEPS.index(row["step"])
            if i + 1 == len(STEPS):
                raise Rejected("card is already active")
            self.db.execute("UPDATE workers SET step=? WHERE id=?", (STEPS[i + 1], wid))
            return STEPS[i + 1]

    def request_payout(self, key, wid, cents, rail, behaviour="ok"):
        fingerprint = f"{wid}|{cents}|{rail}"
        with self.tx():
            prior = self.one("SELECT * FROM payouts WHERE idem_key=?", key)
            if prior:
                if prior["fingerprint"] != fingerprint:
                    raise Rejected("this idempotency key was already used for a different request")
                self.note(prior["id"], "api", "same idempotency key received again: returned the first payout")
                return dict(prior), True
            worker = self.one("SELECT step FROM workers WHERE id=?", wid)
            if not worker:
                raise Rejected("unknown worker", 404)
            if rail == "card" and worker["step"] != "card_active":
                raise Rejected("pay card is not active yet: finish onboarding or use bank transfer (ACH)", 422)
            if cents > self.balance(wid):
                raise Rejected("amount is more than the available balance", 422)
            pid = f"po_{self.one('SELECT COUNT(*) FROM payouts')[0] + 1:04d}"
            self.db.execute(
                "INSERT INTO payouts VALUES(?,?,?,?,?,?,?,?)",
                (pid, wid, cents, rail, key, fingerprint, "reserved", behaviour),
            )
            self.post(pid, "reserve", wid, IN_FLIGHT, cents)
            self.note(pid, "api", "money reserved from the balance before calling the partner")
        # The reservation is committed first, so a crash during the partner call cannot lose it.
        self.send(pid)
        return self.payout(pid), False

    def partner_call(self, ref, cents, behaviour):
        """The partner dedupes on our reference, as real card and ACH APIs do."""
        self.db.execute(
            "INSERT OR IGNORE INTO partner VALUES(?,?,?)",
            (ref, cents, "declined" if behaviour == "declined" else "paid"),
        )
        return self.one("SELECT status FROM partner WHERE ref=?", ref)["status"]

    def send(self, pid):
        with self.tx():
            p = self.payout(pid)
            behaviour = p["behaviour"]
            status = self.partner_call(pid, p["cents"], behaviour)
            if behaviour == "timeout_after_paying":
                self.move(pid, "unknown", "partner", "request timed out: outcome unknown, money stays reserved")
                return
            if status == "declined":
                self.move(pid, "failed", "partner", "partner declined: reservation released to the balance")
                return
            self.move(pid, "sent", "partner", "partner accepted the request")
        if behaviour == "lost_webhook":
            return
        settled = {"event_id": f"evt_{pid}_settled", "ref": pid, "status": "settled"}
        self.deliver(settled)
        if behaviour == "duplicate_webhook":
            self.deliver(settled)
        if behaviour == "out_of_order":
            self.deliver({"event_id": f"evt_{pid}_processing", "ref": pid, "status": "sent"})

    def deliver(self, event):
        body = json.dumps(event, sort_keys=True).encode()
        return self.webhook(body, sign(body))

    def webhook(self, body: bytes, signature: str):
        if not hmac.compare_digest(sign(body), signature or ""):
            raise Rejected("bad webhook signature", 401)
        try:
            event = json.loads(body)
            eid, ref, status = str(event["event_id"]), str(event["ref"]), str(event["status"])
        except (ValueError, KeyError, TypeError) as exc:
            raise Rejected("malformed webhook", 422) from exc
        if status not in ALLOWED:
            raise Rejected("unknown status", 422)
        with self.tx():
            self.payout(ref)
            if self.one("SELECT 1 FROM seen_events WHERE event_id=?", eid):
                self.note(ref, "webhook", f"duplicate delivery of {eid}: ignored")
                return "duplicate"
            self.db.execute("INSERT INTO seen_events VALUES(?)", (eid,))
            return "applied" if self.move(ref, status, "webhook", f"webhook says {status}") else "stale"

    def move(self, pid, state, source, note):
        p = self.payout(pid)
        if state not in ALLOWED[p["state"]]:
            self.note(pid, source, f"{note}: ignored, payout is already {p['state']}")
            return False
        self.db.execute("UPDATE payouts SET state=? WHERE id=?", (state, pid))
        if state == "settled":
            self.post(pid, "settle", IN_FLIGHT, PAID_OUT, p["cents"])
        elif state == "failed":
            self.post(pid, "release", IN_FLIGHT, p["worker"], p["cents"])
        elif state == "returned":
            self.post(pid, "return", PAID_OUT, p["worker"], p["cents"])
        self.note(pid, source, note)
        return True

    def bank_return(self, pid):
        with self.tx():
            p = self.payout(pid)
            if p["rail"] != "ach" or p["state"] != "settled":
                raise Rejected("only a settled bank transfer can be returned")
            self.db.execute("UPDATE partner SET status='returned' WHERE ref=?", (pid,))
        return self.deliver({"event_id": f"evt_{pid}_returned", "ref": pid, "status": "returned"})

    def reconcile(self):
        """Compare the partner statement with our payout states and check the ledger's own invariants."""
        target = {"paid": "settled", "declined": "failed", "returned": "returned"}
        with self.lock:
            breaks = []
            for r in self.rows(
                "SELECT p.id, p.state, p.cents, p.worker, q.status, q.cents AS partner_cents "
                "FROM payouts p LEFT JOIN partner q ON q.ref=p.id ORDER BY p.id"
            ):
                want = target.get(r["status"])
                if want != r["state"] or r["cents"] != r["partner_cents"]:
                    breaks.append(
                        {"payout": r["id"], "ours": r["state"], "partner": r["status"] or "no record",
                         "cents": r["cents"], "fix_to": want}
                    )
            open_cents = self.one(
                "SELECT COALESCE(SUM(cents),0) FROM payouts WHERE state IN ('reserved','sent','unknown')"
            )[0]
            wallets = [self.balance(w["id"]) for w in self.rows("SELECT id FROM workers")]
            accounts = wallets + [self.balance(a) for a in (EMPLOYER, IN_FLIGHT, PAID_OUT)]
            checks = [
                {"name": "Every entry has two sides (all accounts sum to zero)", "ok": sum(accounts) == 0},
                {"name": "No worker balance is below zero", "ok": min(wallets) >= 0},
                {"name": "In-flight money equals the open payouts", "ok": self.balance(IN_FLIGHT) == open_cents},
            ]
            return {"breaks": breaks, "checks": checks}

    def apply_partner_record(self, pid):
        with self.tx():
            found = [b for b in self.reconcile()["breaks"] if b["payout"] == pid]
            if not found or not found[0]["fix_to"]:
                raise Rejected("nothing to apply for this payout")
            if not self.move(pid, found[0]["fix_to"], "reconciliation", f"applied partner record: {found[0]['partner']}"):
                raise Rejected("the partner record cannot be applied to this state: review by hand", 422)
            return self.payout(pid)

    def state(self):
        with self.lock:
            workers = [
                {**w, "available": self.balance(w["id"])} for w in self.rows("SELECT * FROM workers ORDER BY id")
            ]
            payouts = self.rows(
                "SELECT p.id, p.worker, w.name, p.cents, p.rail, p.state, p.idem_key, p.behaviour "
                "FROM payouts p JOIN workers w ON w.id=p.worker ORDER BY p.id DESC"
            )
            return {
                "workers": workers,
                "payouts": payouts,
                "audit": self.rows("SELECT payout, source, note FROM audit ORDER BY id DESC LIMIT 30"),
                "entries": self.rows("SELECT ref, kind, src, dst, cents FROM entries ORDER BY id DESC LIMIT 30"),
                "in_flight": self.balance(IN_FLIGHT),
                "paid_out": self.balance(PAID_OUT),
            }
