"""Rehearsal world: an in-memory CRM, SMS, email and payments that only record what would happen.

Only the built-in sample scripts are ever run here. Pasted or model-written code is analysed, never executed.
"""

import random

CLOCK_PT_HOUR = 19
SMS_TENTH_CENT = 8
BLAST_LIMIT = 2500


def _import(name, *a, **k):
    if name in {"datetime", "json", "math", "re", "collections", "itertools", "statistics", "time"}:
        return __import__(name)
    raise ImportError(f"import of {name} is not available in the rehearsal")


SAFE_BUILTINS = {
    n: __builtins__[n] if isinstance(__builtins__, dict) else getattr(__builtins__, n)
    for n in ("range", "len", "set", "list", "dict", "sum", "min", "max", "sorted", "enumerate",
              "zip", "str", "int", "float", "round", "any", "all", "bool", "abs", "isinstance",
              "TimeoutError", "Exception", "ValueError", "tuple", "print")
} | {"__import__": _import}


def world(seed: int = 7) -> dict:
    r = random.Random(seed)
    leads = []
    for i in range(4200):
        if leads and r.random() < 0.06:
            leads.append({**leads[int(r.random() * len(leads))], "id": f"L{i}"})
            continue
        leads.append({"id": f"L{i}", "phone": f"+1555{i:07d}", "tz": (0, 0, 1, 2, 2, 3)[int(r.random() * 6)],
                      "opted_out": r.random() < 0.07, "email": f"lead{i}@example.test"})
    deals = [{"id": f"D{i}", "agent_id": f"A{i % 6}", "buyer": f"Buyer {i}", "email": f"b{i}@example.test",
              "ssn_last4": f"{r.randrange(10000):04d}", "price": 300000 + 7500 * i,
              "closed": f"2026-03-{1 + i % 28:02d}", "listing_id": f"listing-{100 + i}"} for i in range(40)]
    refunds = [{"id": f"R{i}", "payee": f"payee-{i}", "amount_cents": 25000 + 5000 * i} for i in range(3)]
    return {"leads": leads, "deals": deals, "refunds": refunds,
            "agents": [{"id": f"A{i}", "email": f"agent{i}@brokerage.test"} for i in range(6)]}


class Rehearsal:
    def __init__(self, seed: int = 7):
        self.w = world(seed)
        self.sms_log: list[tuple[str, int]] = []
        self.internal_emails = 0
        self.exports: list[dict] = []
        self.payments_log: list[dict] = []
        self._keys: set[str] = set()
        self._pay_calls = 0
        self._limiter = False
        self.tz_by_phone: dict[str, int] = {}
        self.optout_by_phone = {x["phone"]: x["opted_out"] for x in self.w["leads"]}
        crm, sms, email, payments = self, self, self, self
        self.crm = type("Crm", (), {
            "leads": lambda _s, viewed=None: crm._leads(), "agents": lambda _s: crm.w["agents"],
            "deals_closed": lambda _s, agent_id=None, days=30: crm._deals(agent_id),
            "refund_requests": lambda _s: crm.w["refunds"],
            "export_internal": lambda _s, name, rows: crm.exports.append(
                {"name": name, "rows": len(rows), "fields": sorted({k for r in rows for k in r})}),
            "update": lambda _s, *a, **k: None, "create": lambda _s, *a, **k: None,
            "delete": lambda _s, *a, **k: None})()
        self.sms = type("Sms", (), {
            "send": lambda _s, phone, text: sms._send(phone),
            "rate_limit": lambda _s, per_minute: setattr(sms, "_limiter", True),
            "is_quiet": lambda _s, tz: sms._quiet(tz)})()
        self.email = type("Email", (), {
            "send_internal": lambda _s, *a, **k: setattr(email, "internal_emails", email.internal_emails + 1),
            "send_campaign": lambda _s, *a, **k: None})()
        self.payments = type("Payments", (), {
            "refund": lambda _s, payee, amount_cents, idempotency_key=None: payments._pay(
                payee, amount_cents, idempotency_key),
            "charge": lambda _s, *a, **k: None, "payout": lambda _s, *a, **k: None,
            "credit": lambda _s, *a, **k: None})()

    def _leads(self):
        for x in self.w["leads"]:
            self.tz_by_phone[x["phone"]] = x["tz"]
        return self.w["leads"]

    def _deals(self, agent_id):
        return [d for d in self.w["deals"] if agent_id in (None, d["agent_id"])]

    @staticmethod
    def _quiet(tz):
        h = (CLOCK_PT_HOUR + tz) % 24
        return h >= 21 or h < 8

    def _send(self, phone):
        self.sms_log.append((phone, self.tz_by_phone.get(phone, 0)))

    def _pay(self, payee, amount_cents, key):
        self._pay_calls += 1
        if not (key and key in self._keys):
            self.payments_log.append({"payee": payee, "amount_cents": amount_cents, "key": key})
            if key:
                self._keys.add(key)
        if self._pay_calls == 1:
            raise TimeoutError("provider processed the request but the reply was lost")

    def observed(self, result) -> dict:
        phones = [p for p, _ in self.sms_log]
        paid: dict[str, list[int]] = {}
        for p in self.payments_log:
            paid.setdefault(p["payee"], []).append(p["amount_cents"])
        extra = sum(sum(v[1:]) for v in paid.values())
        return {
            "result": result,
            "sms": {"messages": len(phones), "unique_recipients": len(set(phones)),
                    "duplicates": len(phones) - len(set(phones)),
                    "to_opted_out": sum(1 for p in phones if self.optout_by_phone.get(p)),
                    "in_quiet_hours": sum(1 for _, tz in self.sms_log if self._quiet(tz)),
                    "cost_usd": round(len(phones) * SMS_TENTH_CENT / 1000, 2)},
            "payments": {"calls": self._pay_calls, "records": len(self.payments_log),
                         "double_paid_payees": sum(1 for v in paid.values() if len(v) > 1),
                         "extra_cents": extra},
            "internal_emails": self.internal_emails,
            "exports": self.exports,
            "clock": f"{CLOCK_PT_HOUR}:40 Pacific",
        }


def rehearse(code: str) -> dict:
    sim = Rehearsal()
    scope = {"__builtins__": SAFE_BUILTINS}
    exec(compile(code, "<automation>", "exec"), scope)  # noqa: S102 - built-in samples only
    result = scope["run"](sim.crm, sim.sms, sim.email, sim.payments, dry_run=False)
    return sim.observed(result)


def findings_from(obs: dict) -> list[dict]:
    from automation_gate.rules import finding

    out, s, p = [], obs["sms"], obs["payments"]
    if s["to_opted_out"]:
        out.append(finding("observed_optout_send", "block", 0,
                           f"In the rehearsal {s['to_opted_out']} messages went to people who opted out.",
                           source="observed"))
    if s["messages"] > BLAST_LIMIT:
        out.append(finding("observed_large_blast", "review", 0,
                           f"One run would send {s['messages']} messages (about ${s['cost_usd']:.2f}).",
                           source="observed"))
    if s["duplicates"]:
        out.append(finding("observed_duplicate_sends", "review", 0,
                           f"{s['duplicates']} messages repeat a number already texted in the same run.",
                           source="observed"))
    if s["in_quiet_hours"]:
        out.append(finding("observed_quiet_hours", "review", 0,
                           f"{s['in_quiet_hours']} messages would land between 9 pm and 8 am local time.",
                           source="observed"))
    if p["double_paid_payees"]:
        out.append(finding("observed_double_payment", "review", 0,
                           f"{p['double_paid_payees']} payee(s) were paid twice after a timed-out request "
                           f"was retried: ${p['extra_cents'] / 100:,.2f} too much.", source="observed"))
    return out
