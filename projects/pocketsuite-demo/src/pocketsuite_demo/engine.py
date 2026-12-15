"""Deposit-to-payout engine for one solo pro: idempotent charges, a signed and deduplicated
webhook intake, an append-only double-entry ledger, cancellation policy and reminder dedupe.
Money is integer cents. SQLite stands in for Postgres; the schema is portable."""

from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import threading
from datetime import datetime, timedelta

DEMO_NOW = datetime(2026, 12, 15, 9, 0)
WEBHOOK_SECRET = b"whsec_demo_invented_not_a_credential"
DEPOSIT_PCT = 25
CANCEL_WINDOW_H = 24
DISPUTE_FEE = 1500

SERVICES = {
    "full_groom": ("Full groom", 9000),
    "bath_brush": ("Bath and brush", 5500),
    "nail_trim": ("Nail trim", 2000),
    "deshed": ("De-shed treatment", 7500),
    "puppy_intro": ("Puppy intro groom", 4500),
}

EVENT_LEG = {"payment.succeeded": "charge", "payment.refunded": "refund", "payment.disputed": "dispute"}
LEG_EVENT = {v: k for k, v in EVENT_LEG.items()}

SCHEMA = """
CREATE TABLE merchants(id INTEGER PRIMARY KEY, name TEXT, business TEXT, signup_day TEXT,
  expected_daily_charges INTEGER);
CREATE TABLE clients(id INTEGER PRIMARY KEY, merchant_id INTEGER, name TEXT, pet TEXT);
CREATE TABLE appointments(id INTEGER PRIMARY KEY, merchant_id INTEGER, client_id INTEGER,
  service TEXT, price_cents INTEGER, deposit_cents INTEGER, start_ts TEXT, status TEXT);
CREATE TABLE payments(id INTEGER PRIMARY KEY, merchant_id INTEGER, appointment_id INTEGER,
  amount_cents INTEGER, status TEXT, processor_ref TEXT UNIQUE, idempotency_key TEXT UNIQUE,
  created_ts TEXT, recognized INTEGER DEFAULT 0);
CREATE TABLE idempotency(key TEXT PRIMARY KEY, request_hash TEXT, status_code INTEGER, body TEXT);
CREATE TABLE processed_events(event_id TEXT PRIMARY KEY);
CREATE TABLE deferred_events(id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT, processor_ref TEXT,
  type TEXT, amount_cents INTEGER);
CREATE TABLE deliveries(id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT, processor_ref TEXT,
  type TEXT, amount_cents INTEGER, outcome TEXT, detail TEXT, delivered_ts TEXT);
CREATE TABLE statement(id INTEGER PRIMARY KEY AUTOINCREMENT, processor_ref TEXT, type TEXT,
  amount_cents INTEGER, posted_ts TEXT);
CREATE TABLE journal(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, merchant_id INTEGER, leg TEXT,
  kind TEXT, ref TEXT, memo TEXT);
CREATE TABLE journal_lines(id INTEGER PRIMARY KEY AUTOINCREMENT, journal_id INTEGER, account TEXT,
  debit INTEGER DEFAULT 0, credit INTEGER DEFAULT 0);
CREATE TABLE payouts(id INTEGER PRIMARY KEY AUTOINCREMENT, merchant_id INTEGER, day TEXT, status TEXT,
  amount_cents INTEGER, score INTEGER, note TEXT);
CREATE UNIQUE INDEX one_release_per_day ON payouts(merchant_id, day) WHERE status = 'released';
CREATE TABLE sms_log(id INTEGER PRIMARY KEY AUTOINCREMENT, appointment_id INTEGER, dedupe_key TEXT,
  status TEXT, ts TEXT);
CREATE TRIGGER journal_no_update BEFORE UPDATE ON journal
  BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
CREATE TRIGGER journal_no_delete BEFORE DELETE ON journal
  BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
CREATE TRIGGER lines_no_update BEFORE UPDATE ON journal_lines
  BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
CREATE TRIGGER lines_no_delete BEFORE DELETE ON journal_lines
  BEGIN SELECT RAISE(ABORT, 'ledger is append-only'); END;
"""


class EngineError(Exception):
    def __init__(self, status: int, code: str, detail: str = ""):
        super().__init__(code)
        self.status, self.code, self.detail = status, code, detail


def iso(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M")


def parse(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%dT%H:%M")


def sign(body: bytes) -> str:
    return "sha256=" + hmac.new(WEBHOOK_SECRET, body, hashlib.sha256).hexdigest()


class Engine:
    def __init__(self, seeded: bool = True):
        self.lock = threading.RLock()
        self._connect()
        if seeded:
            self._seed()

    def _connect(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def _seed(self) -> None:
        from pocketsuite_demo import seed

        seed.load(self)

    def reset(self) -> None:
        with self.lock:
            self.db.close()
            self._connect()
            self._seed()

    def rows(self, sql: str, *args) -> list[dict]:
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def row(self, sql: str, *args) -> dict | None:
        r = self.db.execute(sql, args).fetchone()
        return dict(r) if r else None

    # ---- ledger -------------------------------------------------------------------------
    def post(self, merchant_id: int, leg: str, ref: str, memo: str, lines: list[tuple[str, int, int]],
             ts: datetime, kind: str = "webhook") -> int:
        if sum(d for _, d, _ in lines) != sum(c for _, _, c in lines) or not lines:
            raise EngineError(500, "unbalanced_entry")
        cur = self.db.execute(
            "INSERT INTO journal(ts,merchant_id,leg,kind,ref,memo) VALUES(?,?,?,?,?,?)",
            (iso(ts), merchant_id, leg, kind, ref, memo),
        )
        jid = cur.lastrowid
        for acct, d, c in lines:
            self.db.execute(
                "INSERT INTO journal_lines(journal_id,account,debit,credit) VALUES(?,?,?,?)",
                (jid, acct, d, c),
            )
        return jid

    def move(self, merchant_id, leg, ref, memo, debit_acct, credit_acct, amount, ts, kind="webhook"):
        return self.post(merchant_id, leg, ref, memo,
                         [(debit_acct, amount, 0), (credit_acct, 0, amount)], ts, kind)

    def balances(self, merchant_id: int | None = None) -> dict[str, int]:
        sql = ("SELECT l.account a, SUM(l.debit - l.credit) n FROM journal_lines l "
               "JOIN journal j ON j.id = l.journal_id")
        args: tuple = ()
        if merchant_id is not None:
            sql += " WHERE j.merchant_id = ?"
            args = (merchant_id,)
        sql += " GROUP BY l.account"
        out = {a: 0 for a in ("clearing", "client_deposits", "pro_earnings",
                              "platform_fee_income", "bank_payouts")}
        out.update({r["a"]: r["n"] for r in self.rows(sql, *args)})
        return out

    def trial_balance(self) -> dict:
        r = self.row("SELECT COALESCE(SUM(debit),0) d, COALESCE(SUM(credit),0) c FROM journal_lines")
        return {"debits": r["d"], "credits": r["c"], "balanced": r["d"] == r["c"]}

    def journal(self, limit: int = 200) -> list[dict]:
        out = self.rows("SELECT * FROM journal ORDER BY id DESC LIMIT ?", limit)
        for j in out:
            j["lines"] = self.rows(
                "SELECT account, debit, credit FROM journal_lines WHERE journal_id=? ORDER BY id", j["id"])
        return out

    # ---- processor simulation -----------------------------------------------------------
    def statement_add(self, ref: str, typ: str, amount: int, ts: datetime) -> None:
        self.db.execute("INSERT INTO statement(processor_ref,type,amount_cents,posted_ts) VALUES(?,?,?,?)",
                        (ref, typ, amount, iso(ts)))

    def originate(self, ref: str, leg: str, ts: datetime) -> dict:
        pay = self._payment_by_ref(ref)
        if leg != "charge":
            self.statement_add(ref, leg, pay["amount_cents"], ts)
        return {"id": f"evt_{ref}_{leg}", "type": LEG_EVENT[leg], "processor_ref": ref,
                "amount_cents": pay["amount_cents"]}

    # ---- booking and payment ------------------------------------------------------------
    def book(self, client_id: int, service: str, start: str, now: datetime = DEMO_NOW) -> dict:
        client = self.row("SELECT * FROM clients WHERE id=?", client_id)
        if not client:
            raise EngineError(404, "unknown_client")
        if service not in SERVICES:
            raise EngineError(422, "unknown_service")
        try:
            start_dt = parse(start)
        except ValueError as e:
            raise EngineError(422, "bad_start", "use YYYY-MM-DDTHH:MM") from e
        if start_dt <= now:
            raise EngineError(422, "start_in_past")
        price = SERVICES[service][1]
        with self.lock:
            cur = self.db.execute(
                "INSERT INTO appointments(merchant_id,client_id,service,price_cents,deposit_cents,"
                "start_ts,status) VALUES(?,?,?,?,?,?,'booked')",
                (client["merchant_id"], client_id, service, price, price * DEPOSIT_PCT // 100, iso(start_dt)),
            )
            self.db.commit()
            return self.appointment(cur.lastrowid)

    def appointment(self, appt_id: int) -> dict:
        a = self.row("SELECT a.*, c.name client, c.pet FROM appointments a JOIN clients c "
                     "ON c.id=a.client_id WHERE a.id=?", appt_id)
        if not a:
            raise EngineError(404, "unknown_appointment")
        a["service_label"] = SERVICES[a["service"]][0]
        return a

    def _payment_by_ref(self, ref: str) -> dict | None:
        return self.row("SELECT * FROM payments WHERE processor_ref=?", ref)

    def create_charge(self, appt_id: int, key: str, now: datetime = DEMO_NOW) -> dict:
        appt = self.appointment(appt_id)
        ref = "ch_" + hashlib.sha1(key.encode()).hexdigest()[:12]
        self.db.execute(
            "INSERT INTO payments(merchant_id,appointment_id,amount_cents,status,processor_ref,"
            "idempotency_key,created_ts) VALUES(?,?,?,?,?,?,?)",
            (appt["merchant_id"], appt_id, appt["deposit_cents"], "processing", ref, key, iso(now)),
        )
        self.statement_add(ref, "charge", appt["deposit_cents"], now)
        return self._payment_by_ref(ref)

    def pay_deposit(self, appt_id: int, key: str, now: datetime = DEMO_NOW) -> tuple[int, dict]:
        if not key:
            raise EngineError(400, "idempotency_key_required")
        req_hash = hashlib.sha256(f"pay:{appt_id}".encode()).hexdigest()
        with self.lock:
            prior = self.row("SELECT * FROM idempotency WHERE key=?", key)
            if prior:
                if prior["request_hash"] != req_hash:
                    return 422, {"error": "idempotency_key_reused_with_different_request"}
                return prior["status_code"], {**json.loads(prior["body"]), "replayed": True}
            appt = self.appointment(appt_id)
            existing = self.row("SELECT * FROM payments WHERE appointment_id=?", appt_id)
            if existing or appt["status"] != "booked":
                err = "deposit_already_paid" if existing else "appointment_" + appt["status"]
                code, body = 409, {"error": err, "charges_for_appointment": self._charge_count(appt_id)}
            else:
                pay = self.create_charge(appt_id, key, now)
                self.deliver_signed(self.originate(pay["processor_ref"], "charge", now), now)
                pay = self._payment_by_ref(pay["processor_ref"])
                code, body = 200, {
                    "payment": pay,
                    "appointment_status": self.appointment(appt_id)["status"],
                    "charges_for_appointment": self._charge_count(appt_id),
                }
            self.db.execute("INSERT INTO idempotency(key,request_hash,status_code,body) VALUES(?,?,?,?)",
                            (key, req_hash, code, json.dumps(body)))
            self.db.commit()
            return code, {**body, "replayed": False}

    def _charge_count(self, appt_id: int) -> int:
        return self.row("SELECT COUNT(*) n FROM payments WHERE appointment_id=?", appt_id)["n"]

    def complete(self, appt_id: int, now: datetime = DEMO_NOW) -> dict:
        with self.lock:
            appt = self.appointment(appt_id)
            if appt["status"] not in ("booked", "deposit_paid"):
                raise EngineError(409, "appointment_" + appt["status"])
            pay = self.row("SELECT * FROM payments WHERE appointment_id=?", appt_id)
            if pay and pay["status"] == "succeeded" and not pay["recognized"]:
                self.move(appt["merchant_id"], "recognize", pay["processor_ref"],
                          "service delivered: deposit becomes earnings", "client_deposits", "pro_earnings",
                          pay["amount_cents"], now)
                self.db.execute("UPDATE payments SET recognized=1 WHERE id=?", (pay["id"],))
            self.db.execute("UPDATE appointments SET status='completed' WHERE id=?", (appt_id,))
            self.db.commit()
            return self.appointment(appt_id)

    def cancel(self, appt_id: int, now: datetime = DEMO_NOW) -> dict:
        with self.lock:
            appt = self.appointment(appt_id)
            if appt["status"] not in ("booked", "deposit_paid"):
                raise EngineError(409, "appointment_" + appt["status"])
            hours = (parse(appt["start_ts"]) - now).total_seconds() / 3600
            inside = hours < CANCEL_WINDOW_H
            fee = refund = 0
            pay = self.row("SELECT * FROM payments WHERE appointment_id=?", appt_id)
            if pay:
                if pay["status"] != "succeeded":
                    raise EngineError(409, "payment_not_settled", "reconcile the charge first")
                if inside:
                    fee = pay["amount_cents"]
                    self.move(appt["merchant_id"], "cancel_fee", pay["processor_ref"],
                              f"cancellation inside {CANCEL_WINDOW_H}h: deposit kept as fee",
                              "client_deposits", "pro_earnings", fee, now, "cancellation")
                    self.db.execute("UPDATE payments SET recognized=1 WHERE id=?", (pay["id"],))
                else:
                    refund = pay["amount_cents"]
                    self.statement_add(pay["processor_ref"], "refund", refund, now)
                    self.apply_leg(pay, "refund", "cancellation", "cancellation outside window: deposit refunded", now)
            self.db.execute("UPDATE appointments SET status='cancelled' WHERE id=?", (appt_id,))
            self.db.commit()
            return {
                "appointment": self.appointment(appt_id),
                "policy": {"window_hours": CANCEL_WINDOW_H, "hours_until_start": round(hours, 1),
                           "inside_window": inside},
                "fee_cents": fee,
                "refund_cents": refund,
            }

    # ---- webhooks -----------------------------------------------------------------------
    def apply_leg(self, pay: dict, leg: str, kind: str, memo: str, ts: datetime) -> None:
        ref, m, amt = pay["processor_ref"], pay["merchant_id"], pay["amount_cents"]
        if leg == "charge":
            self.move(m, "charge", ref, memo, "clearing", "client_deposits", amt, ts, kind)
            self.db.execute("UPDATE payments SET status='succeeded' WHERE id=?", (pay["id"],))
            self.db.execute("UPDATE appointments SET status='deposit_paid' "
                            "WHERE id=? AND status='booked'", (pay["appointment_id"],))
            return
        src = "pro_earnings" if pay["recognized"] else "client_deposits"
        self.move(m, leg, ref, memo, src, "clearing", amt, ts, kind)
        if leg == "dispute":
            self.move(m, "dispute_fee", ref, "processor dispute fee charged to the pro",
                      "pro_earnings", "platform_fee_income", DISPUTE_FEE, ts, kind)
        self.db.execute("UPDATE payments SET status=? WHERE id=?",
                        ("refunded" if leg == "refund" else "disputed", pay["id"]))

    def _log(self, evt: dict, outcome: str, detail: str, ts: datetime) -> dict:
        self.db.execute(
            "INSERT INTO deliveries(event_id,processor_ref,type,amount_cents,outcome,detail,delivered_ts) "
            "VALUES(?,?,?,?,?,?,?)",
            (evt["id"], evt["processor_ref"], evt["type"], evt["amount_cents"], outcome, detail, iso(ts)),
        )
        return {"event_id": evt["id"], "type": evt["type"], "outcome": outcome, "detail": detail}

    def _apply_event(self, pay: dict, leg: str, memo: str, ts: datetime) -> str:
        want = "processing" if leg == "charge" else "succeeded"
        if pay["status"] != want:
            return "ignored_state"
        self.apply_leg(pay, leg, "webhook", memo, ts)
        return "applied"

    def process_event(self, evt: dict, ts: datetime = DEMO_NOW) -> dict:
        with self.lock:
            if self.row("SELECT 1 FROM processed_events WHERE event_id=?", evt["id"]):
                return self._log(evt, "duplicate_ignored", "event id already processed: no ledger change", ts)
            leg = EVENT_LEG.get(evt["type"])
            pay = self._payment_by_ref(evt["processor_ref"])
            if not leg:
                return self._log(evt, "unknown_type", evt["type"], ts)
            if not pay:
                return self._log(evt, "unknown_charge", "no payment for this processor ref", ts)
            if evt["amount_cents"] != pay["amount_cents"]:
                return self._log(evt, "rejected_amount_mismatch", "event amount differs from the charge", ts)
            self.db.execute("INSERT INTO processed_events(event_id) VALUES(?)", (evt["id"],))
            if leg != "charge" and pay["status"] == "processing":
                self.db.execute("INSERT INTO deferred_events(event_id,processor_ref,type,amount_cents) "
                                "VALUES(?,?,?,?)", (evt["id"], evt["processor_ref"], evt["type"], evt["amount_cents"]))
                result = self._log(evt, "deferred_out_of_order", "arrived before the charge: parked", ts)
            else:
                outcome = self._apply_event(pay, leg, f"webhook {evt['id']}", ts)
                result = self._log(evt, outcome, "posted" if outcome == "applied" else "charge not in a state "
                                   "that allows this transition", ts)
                if leg == "charge" and outcome == "applied":
                    result["released"] = self._replay_deferred(evt["processor_ref"], ts)
            self.db.commit()
            return result

    def _replay_deferred(self, ref: str, ts: datetime) -> list[dict]:
        out = []
        for d in self.rows("SELECT * FROM deferred_events WHERE processor_ref=? ORDER BY id", ref):
            pay = self._payment_by_ref(ref)
            leg = EVENT_LEG[d["type"]]
            outcome = self._apply_event(pay, leg, f"deferred webhook {d['event_id']}", ts)
            self._log({"id": d["event_id"], "processor_ref": ref, "type": d["type"],
                       "amount_cents": d["amount_cents"]},
                      "applied_from_deferred" if outcome == "applied" else outcome, "replayed after the charge", ts)
            out.append({"event_id": d["event_id"], "outcome": outcome})
        self.db.execute("DELETE FROM deferred_events WHERE processor_ref=?", (ref,))
        return out

    def deliver_signed(self, evt: dict, ts: datetime = DEMO_NOW) -> dict:
        body = json.dumps(evt, sort_keys=True).encode()
        return self.deliver_raw(body, sign(body), ts)

    def deliver_raw(self, body: bytes, signature: str, ts: datetime = DEMO_NOW) -> dict:
        if not hmac.compare_digest((signature or "").encode(), sign(body).encode()):
            raise EngineError(400, "bad_signature")
        try:
            evt = json.loads(body)
            missing = [k for k in ("id", "type", "processor_ref", "amount_cents") if k not in evt]
        except (ValueError, TypeError) as e:
            raise EngineError(422, "malformed_event") from e
        if missing:
            raise EngineError(422, "malformed_event", "missing " + ",".join(missing))
        return self.process_event(evt, ts)

    def deliveries(self, limit: int = 100) -> list[dict]:
        return self.rows("SELECT * FROM deliveries ORDER BY id DESC LIMIT ?", limit)

    # ---- chaos --------------------------------------------------------------------------
    SCENARIOS = {
        "duplicate": ["charge", "charge", "charge"],
        "out_of_order": ["refund", "charge"],
        "delayed_dispute": ["dispute", "dispute", "charge"],
        "storm": ["dispute", "charge", "charge", "dispute"],
    }

    def chaos(self, scenario: str, now: datetime = DEMO_NOW) -> dict:
        if scenario not in self.SCENARIOS:
            raise EngineError(404, "unknown_scenario")
        with self.lock:
            client = self.row("SELECT id FROM clients WHERE merchant_id=1 ORDER BY id DESC LIMIT 1")
            start = iso(now + timedelta(days=9))
            appt = self.book(client["id"], "full_groom", start, now)
            n = self.row("SELECT COUNT(*) n FROM payments")["n"]
            pay = self.create_charge(appt["id"], f"chaos-{scenario}-{n}", now)
            ref = pay["processor_ref"]
            legs = self.SCENARIOS[scenario]
            events = {leg: self.originate(ref, leg, now) for leg in dict.fromkeys(legs)}
            results = [self.deliver_signed(events[leg], now) for leg in legs]
            return {
                "scenario": scenario,
                "processor_ref": ref,
                "deliveries": results,
                "payment": self._payment_by_ref(ref),
                "trial_balance": self.trial_balance(),
            }

    # ---- reminders ----------------------------------------------------------------------
    def run_reminders(self, now: datetime = DEMO_NOW) -> dict:
        with self.lock:
            sent = suppressed = 0
            horizon = iso(now + timedelta(hours=48))
            due = self.rows("SELECT * FROM appointments WHERE status IN ('booked','deposit_paid') "
                            "AND start_ts > ? AND start_ts <= ? AND merchant_id=1 ORDER BY start_ts",
                            iso(now), horizon)
            for a in due:
                key = f"sms:reminder:{a['id']}:{a['start_ts']}"
                seen = self.row("SELECT 1 FROM sms_log WHERE dedupe_key=? AND status='sent'", key)
                status = "suppressed_duplicate" if seen else "sent"
                sent += status == "sent"
                suppressed += status != "sent"
                self.db.execute("INSERT INTO sms_log(appointment_id,dedupe_key,status,ts) VALUES(?,?,?,?)",
                                (a["id"], key, status, iso(now)))
            self.db.commit()
            return {"due": len(due), "sent": sent, "suppressed": suppressed}

    def sms_log(self, limit: int = 50) -> list[dict]:
        return self.rows("SELECT s.*, c.name client, c.pet, a.start_ts FROM sms_log s "
                         "JOIN appointments a ON a.id=s.appointment_id JOIN clients c ON c.id=a.client_id "
                         "ORDER BY s.id DESC LIMIT ?", limit)
