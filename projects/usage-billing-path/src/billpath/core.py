import os
import threading
import time
import uuid
from pathlib import Path

import psycopg
import redis
from psycopg.rows import dict_row

HERE = Path(__file__).parent
STREAM, GROUP = "bp:usage", "ledger"
PERIOD_DAYS = 31
MICROS = 1_000_000

PRODUCTS = [
    # id, name, unit, unit_size, price_micros, increment, minimum
    ("stt-batch", "Speech-to-text, pre-recorded", "audio second", 3600, 360_000, 1, 1),
    ("stt-realtime", "Speech-to-text, realtime", "session second", 3600, 480_000, 1, 15),
    ("tts", "Text-to-speech", "character", 1000, 30_000, 1, 1),
    ("llm", "LLM gateway", "token", 1_000_000, 2_500_000, 1, 1),
]
ACCOUNTS = [
    # id, name, plan, budget, requests per second, discount %, monthly commit, commit start day
    ("harbor", "Harbor Notes", "free credits", 5 * MICROS, 5, 0, 0, 1),
    ("northline", "Northline Contact Center", "committed contract", 10_000 * MICROS, 50, 20, 310 * MICROS, 11),
    ("quill", "Quill Clinic Scribe", "pay as you go", 500 * MICROS, 10, 0, 0, 1),
]
TEAMS = [
    ("harbor", "app", 5 * MICROS),
    ("northline", "support", 8_000 * MICROS),
    ("northline", "research", 2 * MICROS),
    ("quill", "clinic", 500 * MICROS),
]
SEED_USAGE = [
    ("harbor", "app", "stt-batch", 5400), ("harbor", "app", "llm", 120_000), ("harbor", "app", "tts", 8_000),
    ("northline", "support", "stt-realtime", 1_450_000), ("northline", "support", "stt-batch", 900_000),
    ("northline", "support", "tts", 1_200_000), ("northline", "research", "llm", 500_000),
    ("quill", "clinic", "stt-realtime", 9), ("quill", "clinic", "stt-realtime", 1_860),
    ("quill", "clinic", "stt-batch", 40_000),
]
REASONS = {
    "allowed": "Allowed",
    "duplicate": "Same request ID as before. Not charged again",
    "unknown_product": "No such product",
    "unknown_team": "No such team",
    "not_entitled": "This customer's plan does not include this product",
    "rate_limited": "Over the requests-per-second limit",
    "insufficient_balance": "Not enough balance left",
    "team_cap": "Over this team's spend limit",
}
STATUS = {"allowed": 200, "duplicate": 200, "unknown_product": 404, "unknown_team": 404, "not_entitled": 403,
          "rate_limited": 429, "insufficient_balance": 402, "team_cap": 402}


class Billing:
    def __init__(self, database_url=None, redis_url=None):
        self.db = psycopg.connect(database_url or os.environ["DATABASE_URL"], autocommit=True, row_factory=dict_row)
        self.r = redis.Redis.from_url(redis_url or os.environ["REDIS_URL"], decode_responses=True)
        self.script = self.r.register_script((HERE / "gate.lua").read_text())
        self.lock = threading.RLock()
        self.log = []

    def q(self, sql, *args):
        with self.lock:
            cur = self.db.execute(sql, args or None)
            return cur.fetchall() if cur.description else []

    def audit(self, entry):
        self.q("INSERT INTO audit (entry) VALUES (%s)", entry)

    def reset(self):
        with self.lock:
            self.q((HERE / "schema.sql").read_text())
            for key in self.r.scan_iter("bp:*"):
                self.r.delete(key)
            self.r.xgroup_create(STREAM, GROUP, id="0", mkstream=True)
            self.log = []
            for p in PRODUCTS:
                self._add_product(p)
            for a in ACCOUNTS:
                self.q("INSERT INTO accounts VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", *a)
                self.r.hset(f"bp:acct:{a[0]}", mapping={"budget": a[3], "spent": 0, "rate": 1000, "discount": a[5]})
                self.r.sadd(f"bp:ent:{a[0]}", *[p[0] for p in PRODUCTS])
            for account, team, cap in TEAMS:
                self.q("INSERT INTO teams VALUES (%s,%s,%s)", account, team, cap)
                self.r.hset(f"bp:team:{account}:{team}", mapping={"cap": cap, "spent": 0})
            for i, (account, team, product, quantity) in enumerate(SEED_USAGE):
                self.gate(account, team, product, quantity, f"seed-{i:02d}")
            for a in ACCOUNTS:
                self.r.hset(f"bp:acct:{a[0]}", "rate", a[4])
            self.log = []
            self.drain()
            self.audit("Sample data loaded")

    def _add_product(self, p):
        self.q("INSERT INTO products VALUES (%s,%s,%s,%s,%s,%s,%s)", *p)
        self.r.hset(f"bp:prod:{p[0]}", mapping={"unit_size": p[3], "price": p[4], "increment": p[5], "minimum": p[6]})

    def launch(self, product, accounts):
        """A new product is one row plus entitlements. Gate, meter and invoice read it from there."""
        with self.lock:
            known = {a["id"] for a in self.q("SELECT id FROM accounts")}
            if not accounts or not set(accounts) <= known:
                raise ValueError("Choose at least one existing customer")
            if self.q("SELECT 1 FROM products WHERE id = %s", product[0]):
                raise ValueError(f"A product with the ID {product[0]} already exists")
            self._add_product(product)
            for account in accounts:
                self.r.sadd(f"bp:ent:{account}", product[0])
            self.audit(f"Launched {product[1]} for {', '.join(accounts)}")

    def gate(self, account, team, product, quantity, request_id=None):
        request_id = request_id or uuid.uuid4().hex[:10]
        if not self.r.exists(f"bp:acct:{account}"):
            raise ValueError("No such customer")
        keys = [f"bp:idem:{account}:{request_id}", f"bp:acct:{account}", f"bp:ent:{account}", f"bp:prod:{product}",
                f"bp:team:{account}:{team}", f"bp:rl:{account}:{int(time.time())}", STREAM]
        start = time.perf_counter()
        code, detail = self.script(keys=keys, args=[account, request_id, team, product, quantity])
        elapsed = (time.perf_counter() - start) * 1000
        billed, amount = (int(x) for x in detail.split(":")) if detail else (0, 0)
        decision = {"request_id": request_id, "account": account, "team": team, "product": product,
                    "quantity": quantity, "billed_quantity": billed,
                    "amount_micros": amount if code == "allowed" else 0, "code": code, "status": STATUS[code],
                    "reason": REASONS[code], "gate_ms": round(elapsed, 2)}
        self.log = [decision, *self.log][:40]
        return decision

    def _record(self, e):
        return bool(self.q(
            "INSERT INTO usage_events (account_id, request_id, team, product_id, quantity, billed_quantity,"
            " amount_micros) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING RETURNING 1",
            e["account_id"], e["request_id"], e["team"], e["product_id"], int(e["quantity"]),
            int(e["billed_quantity"]), int(e["amount_micros"])))

    def drain(self):
        """Move queued usage into the ledger. Delivery is at least once, so the insert ignores repeats."""
        with self.lock:
            # "0" first re-reads anything taken but not acknowledged before a crash.
            for cursor in ("0", ">"):
                while True:
                    batch = self.r.xreadgroup(GROUP, "w1", {STREAM: cursor}, count=100)
                    entries = batch[0][1] if batch else []
                    if not entries:
                        break
                    for entry_id, event in entries:
                        if event and not self._record(event):
                            self.r.incr("bp:duplicates")
                        self.r.xack(STREAM, GROUP, entry_id)

    def redeliver(self, count=5):
        with self.lock:
            self.drain()
            recent = self.r.xrevrange(STREAM, count=count)
            for _, event in recent:
                self.r.xadd(STREAM, event)
            self.drain()
            self.audit(f"Queue delivered {len(recent)} usage events a second time; the ledger ignored them")
            return len(recent)

    def lose_event(self):
        with self.lock:
            self.drain()
            row = self.q("DELETE FROM usage_events WHERE ctid = (SELECT ctid FROM usage_events ORDER BY at DESC,"
                         " request_id DESC LIMIT 1) RETURNING account_id, request_id")
            return row[0] if row else None

    def top_up(self, account, amount_micros, payment_id=None, deliver=1):
        """The simulated card processor records the payment, then sends a notice `deliver` times."""
        with self.lock:
            if not self.q("SELECT 1 FROM accounts WHERE id = %s", account):
                raise ValueError("No such customer")
            payment_id = payment_id or f"pay_{uuid.uuid4().hex[:8]}"
            self.q("INSERT INTO payments VALUES (%s,%s,%s) ON CONFLICT DO NOTHING", payment_id, account, amount_micros)
            for _ in range(deliver):
                self.apply_payment(payment_id)
            return payment_id

    def apply_payment(self, payment_id):
        with self.lock, self.db.transaction():
            row = self.q("INSERT INTO credits SELECT * FROM payments WHERE payment_id = %s ON CONFLICT DO NOTHING"
                         " RETURNING account_id, amount_micros", payment_id)
            if row:
                self.r.hincrby(f"bp:acct:{row[0]['account_id']}", "budget", row[0]["amount_micros"])
                self.audit(f"Payment {payment_id} added to {row[0]['account_id']}")

    def reconcile(self):
        with self.lock:
            self.drain()
            findings = []
            ledger = {(r["account_id"], r["request_id"]) for r in self.q("SELECT account_id, request_id FROM usage_events")}
            queued = {(e["account_id"], e["request_id"]): e for _, e in self.r.xrange(STREAM)}
            for key, e in queued.items():
                if key not in ledger:
                    findings.append({"kind": "usage", "account": key[0], "ref": key[1],
                                     "amount_micros": int(e["amount_micros"]),
                                     "text": "Charged at the gate but missing from the ledger, so not invoiced"})
            for p in self.q("SELECT p.* FROM payments p LEFT JOIN credits c USING (payment_id)"
                            " WHERE c.payment_id IS NULL"):
                findings.append({"kind": "payment", "account": p["account_id"], "ref": p["payment_id"],
                                 "amount_micros": p["amount_micros"],
                                 "text": "Paid at the card processor but never added to the balance"})
            totals = []
            for a in self.q("SELECT id, name FROM accounts ORDER BY id"):
                gate = int(self.r.hget(f"bp:acct:{a['id']}", "spent"))
                books = self.q("SELECT COALESCE(SUM(amount_micros), 0)::bigint AS s FROM usage_events"
                               " WHERE account_id = %s", a["id"])[0]["s"]
                totals.append({"account": a["name"], "gate_micros": gate, "ledger_micros": books,
                               "difference_micros": gate - books})
            return {"findings": findings, "totals": totals,
                    "duplicates_ignored": int(self.r.get("bp:duplicates") or 0)}

    def repair(self):
        with self.lock:
            findings = self.reconcile()["findings"]
            queued = {(e["account_id"], e["request_id"]): e for _, e in self.r.xrange(STREAM)}
            for f in findings:
                if f["kind"] == "usage":
                    self._record(queued[(f["account"], f["ref"])])
                    self.audit(f"Replayed request {f['ref']} into the ledger for {f['account']}")
                else:
                    self.apply_payment(f["ref"])
            return len(findings)

    def invoice(self, account):
        with self.lock:
            self.drain()
            rows = self.q("SELECT * FROM accounts WHERE id = %s", account)
            if not rows:
                raise ValueError("No such customer")
            a = rows[0]
            lines = self.q(
                "SELECT p.name, p.unit, p.unit_size, p.price_micros, COUNT(*)::int AS requests,"
                " SUM(u.billed_quantity)::bigint AS quantity, SUM(u.amount_micros)::bigint AS amount_micros"
                " FROM usage_events u JOIN products p ON p.id = u.product_id WHERE u.account_id = %s"
                " GROUP BY p.id ORDER BY p.name", account)
            usage = sum(line["amount_micros"] for line in lines)
            paid = self.q("SELECT COALESCE(SUM(amount_micros), 0)::bigint AS s FROM credits WHERE account_id = %s",
                          account)[0]["s"]
            adjustments, due = summarise(a, usage, paid)
            return {"account": a["name"], "plan": a["plan"], "discount_pct": a["discount_pct"], "lines": lines,
                    "usage_micros": usage, "adjustments": adjustments, "due_micros": due,
                    "due_cents": (due + 5000) // 10000,
                    "balance_micros": int(self.r.hget(f"bp:acct:{account}", "budget"))
                    - int(self.r.hget(f"bp:acct:{account}", "spent"))}


def prorate(monthly_micros, start_day, days=PERIOD_DAYS):
    """Charge for the days from start_day to the end of the month, inclusive, rounded half up."""
    active = days - start_day + 1
    return (monthly_micros * active * 2 + days) // (days * 2), active


def summarise(account, usage, paid):
    lines, due = [], usage
    if account["commit_micros"]:
        fee, active = prorate(account["commit_micros"], account["commit_start_day"])
        covered = min(usage, fee)
        lines = [{"label": f"Monthly commitment, {active} of {PERIOD_DAYS} days", "amount_micros": fee},
                 {"label": "Usage covered by the commitment", "amount_micros": -covered}]
        due = fee + usage - covered
    # On the free plan the starting balance is a grant; elsewhere the budget is only a ceiling.
    credit = paid + (account["budget_micros"] if account["plan"] == "free credits" else 0)
    applied = min(due, credit)
    if applied:
        lines.append({"label": "Credits applied", "amount_micros": -applied})
    return lines, due - applied
