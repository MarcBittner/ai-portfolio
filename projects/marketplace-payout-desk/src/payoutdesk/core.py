"""Every run is rebuilt from the list of steps the browser sends, so nothing is stored."""

import hashlib
import hmac
import json
from decimal import Decimal

COMMISSION_PCT = 15
MAX_STEPS = 80
SECRETS = {"card": b"demo-card-signing-key", "wallet": b"demo-wallet-signing-key"}

VENDORS = {
    "v1": {"name": "Lantern Code Studio", "skills": ["python", "payments", "api"], "rate": 62000, "free_in_days": 2},
    "v2": {"name": "R. Okonjo (independent)", "skills": ["react", "python", "search"], "rate": 48000, "free_in_days": 0},
    "v3": {"name": "Tidewater Data Co-op", "skills": ["python", "search", "llm"], "rate": 71000, "free_in_days": 10},
    "v4": {"name": "M. Farrow (independent)", "skills": ["react", "api"], "rate": 39000, "free_in_days": 5},
}
JOBS = {
    "j1": {"title": "Add a second payment method to a booking site", "needs": ["payments", "api"], "days": 5, "max_rate": 65000, "start_within": 7},
    "j2": {"title": "Make product search understand plain questions", "needs": ["search", "llm"], "days": 8, "max_rate": 75000, "start_within": 14},
    "j3": {"title": "Rebuild a customer account page", "needs": ["react", "api"], "days": 4, "max_rate": 45000, "start_within": 7},
}


def match(job_id):
    job = JOBS[job_id]
    out = []
    for vid, v in VENDORS.items():
        have = [s for s in job["needs"] if s in v["skills"]]
        missing = [s for s in job["needs"] if s not in v["skills"]]
        in_rate, in_time = v["rate"] <= job["max_rate"], v["free_in_days"] <= job["start_within"]
        score = round(60 * len(have) / len(job["needs"])) + 25 * in_rate + 15 * in_time
        why = [f"has {', '.join(have) or 'none of the skills'}"]
        if missing:
            why.append(f"lacks {', '.join(missing)}")
        why.append("rate within budget" if in_rate else "rate above budget")
        why.append("can start in time" if in_time else f"free only in {v['free_in_days']} days")
        out.append({"id": vid, "name": v["name"], "rate": v["rate"], "score": score, "why": "; ".join(why)})
    return sorted(out, key=lambda r: (-r["score"], r["rate"]))


def commission(amount):
    return amount * COMMISSION_PCT // 100


def sign(gateway, body):
    return hmac.new(SECRETS[gateway], body.encode(), hashlib.sha256).hexdigest()


def encode(gateway, event_id, kind, order, amount):
    """The two gateways name and shape the same facts differently."""
    if gateway == "card":
        kinds = {"paid": "charge.succeeded", "refunded": "charge.refunded"}
        data = {"id": event_id, "type": kinds[kind], "data": {"metadata": {"order": order}, "amount": amount, "currency": "usd"}}
    else:
        kinds = {"paid": "PAYMENT.CAPTURE.COMPLETED", "refunded": "PAYMENT.CAPTURE.REFUNDED"}
        data = {"event_id": event_id, "event_type": kinds[kind],
                "resource": {"custom_id": order, "amount": {"value": f"{amount // 100}.{amount % 100:02d}", "currency_code": "USD"}}}
    return json.dumps(data, separators=(",", ":"))


def decode(gateway, body):
    d = json.loads(body)
    if gateway == "card":
        kind = {"charge.succeeded": "paid", "charge.refunded": "refunded"}[d["type"]]
        return {"id": d["id"], "kind": kind, "order": d["data"]["metadata"]["order"], "amount": d["data"]["amount"]}
    kind = {"PAYMENT.CAPTURE.COMPLETED": "paid", "PAYMENT.CAPTURE.REFUNDED": "refunded"}[d["event_type"]]
    r = d["resource"]
    return {"id": d["event_id"], "kind": kind, "order": r["custom_id"], "amount": int(Decimal(r["amount"]["value"]) * 100)}


class Run:
    def __init__(self, safe):
        self.safe = safe
        self.orders = {}
        self.entries = []
        self.log = []
        self.seen = set()
        self.parked = []
        self.events = 0

    def say(self, verdict, text, raw=None):
        self.log.append({"verdict": verdict, "text": text, "raw": raw})

    def post(self, order, memo, **lines):
        assert sum(lines.values()) == 0, lines
        self.entries.append({"order": order, "memo": memo, "lines": lines})

    def balance(self, account, order=None):
        return sum(e["lines"].get(account, 0) for e in self.entries if order in (None, e["order"]))

    def event(self, order_id, kind):
        self.events += 1
        o = self.orders[order_id]
        body = encode(o["gateway"], f"evt_{self.events}", kind, order_id, o["amount"])
        return o["gateway"], body, sign(o["gateway"], body)

    def receive(self, gateway, body, signature, source="webhook"):
        if self.safe and not hmac.compare_digest(signature, sign(gateway, body)):
            self.say("refused", f"{source}: signature does not match, nothing posted", body)
            return
        ev = decode(gateway, body)
        o = self.orders.get(ev["order"])
        if o is None:
            self.say("refused", f"{source}: no such order", body)
            return
        if self.safe:
            if ev["id"] in self.seen:
                self.say("ignored", f"{source}: {ev['id']} was already applied", body)
                return
            if gateway != o["gateway"] or ev["amount"] != o["amount"]:
                self.say("refused", f"{source}: gateway or amount differs from the order", body)
                return
            if ev["kind"] == "paid" and o["status"] != "awaiting payment":
                self.say("ignored", f"{source}: order {ev['order']} is already {o['status']}", body)
                return
            if ev["kind"] == "refunded" and o["status"] == "awaiting payment":
                self.parked.append((gateway, body, signature))
                self.say("held", f"{source}: refund arrived before its payment, held until the payment is known", body)
                return
            if ev["kind"] == "refunded" and o["status"] == "refunded":
                self.say("ignored", f"{source}: already refunded", body)
                return
        self.seen.add(ev["id"])
        self.apply(o, ev, source, body)
        if self.safe and ev["kind"] == "paid":
            held = [p for p in self.parked if decode(p[0], p[1])["order"] == o["id"]]
            for p in held:
                self.parked.remove(p)
                self.receive(*p, source="held refund")

    def apply(self, o, ev, source, body):
        amount, fee = ev["amount"], commission(ev["amount"])
        if ev["kind"] == "paid":
            self.post(o["id"], "payment", gateway=amount, vendor=-(amount - fee), commission=-fee)
            o["status"] = "paid"
        else:
            self.post(o["id"], "refund", gateway=-amount, vendor=amount - fee, commission=fee)
            o["status"] = "refunded"
        self.say("applied", f"{source}: {ev['kind']} {ev['order']} {money(amount)}", body)

    def book(self, job, vendor, gateway):
        oid = f"o{len(self.orders) + 1}"
        amount = VENDORS[vendor]["rate"] * JOBS[job]["days"]
        self.orders[oid] = {"id": oid, "job": job, "vendor": vendor, "gateway": gateway, "amount": amount,
                            "status": "awaiting payment", "delivered": False, "captured": False, "returned": False, "payouts": 0}
        self.say("applied", f"booked {oid}: {VENDORS[vendor]['name']}, {money(amount)} by {gateway} gateway")

    def step(self, s):
        do = s["do"]
        if do == "book":
            return self.book(s["job"], s["vendor"], s["gateway"])
        if do == "reconcile":
            return self.reconcile()
        o = self.orders.get(s["order"])
        if o is None:
            return self.say("refused", "no such order")
        oid = o["id"]
        if do == "pay":
            if o["captured"]:
                return self.say("refused", f"the gateway already holds a payment for {oid}")
            o["captured"] = True
            sent = self.event(oid, "paid")
            if s["delivery"] == "lost":
                self.say("lost", f"the gateway took {money(o['amount'])} for {oid}; its webhook never arrived")
                return
            self.receive(*sent)
            if s["delivery"] == "twice":
                self.receive(*sent)
        elif do == "forge":
            gateway, body, _ = self.event(oid, "paid")
            self.receive(gateway, body, "0" * 64, source="stranger's webhook")
        elif do == "refund":
            if not o["captured"] or o["returned"]:
                return self.say("refused", f"the gateway has nothing to return for {oid}")
            o["returned"] = True
            self.receive(*self.event(oid, "refunded"))
        elif do == "deliver":
            o["delivered"] = True
            self.say("applied", f"client accepted the work on {oid}")
        elif do == "payout":
            self.payout(o)

    def payout(self, o):
        oid = o["id"]
        if self.safe:
            why = ("already paid out" if o["payouts"] else "the order is not paid" if o["status"] != "paid"
                   else "the client has not accepted the work" if not o["delivered"] else "")
            if why:
                return self.say("refused", f"payout {oid}: {why}")
        share = o["amount"] - commission(o["amount"])
        o["payouts"] += 1
        self.post(oid, "payout", vendor=share, gateway=-share)
        self.say("applied", f"paid {money(share)} to {VENDORS[o['vendor']]['name']} for {oid}")

    def reconcile(self):
        found = 0
        for o in list(self.orders.values()):
            for kind, happened, known in (("paid", o["captured"], {"paid", "refunded"}), ("refunded", o["returned"], {"refunded"})):
                if happened and o["status"] not in known:
                    found += 1
                    self.receive(*self.event(o["id"], kind), source="reconciliation")
        self.say("applied", f"reconciliation: {found} event(s) read from the gateways that the ledger lacked")

    def money_check(self):
        rows = []
        for oid, o in self.orders.items():
            share = o["amount"] - commission(o["amount"])
            held = o["amount"] * o["captured"] - o["amount"] * o["returned"] - share * o["payouts"]
            books = self.balance("gateway", oid)
            faults = []
            if books != held:
                faults.append(f"books say {money(books)}, the gateway holds {money(held)}")
            if o["payouts"] > 1:
                faults.append(f"vendor paid {o['payouts']} times")
            if o["payouts"] and not o["captured"]:
                faults.append("vendor paid for money the client never sent")
            if o["payouts"] and o["returned"]:
                faults.append(f"refunded after payout: recover {money(share)} from the vendor")
            rows.append({"order": oid, "books": books, "gateway": held, "faults": faults,
                         "clawback_only": bool(faults) and all(f.startswith("refunded after") for f in faults)})
        return rows

    def view(self):
        orders = [{**o, "vendor_name": VENDORS[o["vendor"]]["name"], "title": JOBS[o["job"]]["title"], "commission": commission(o["amount"])}
                  for o in self.orders.values()]
        accounts = {a: self.balance(a) for a in ("gateway", "vendor", "commission")}
        return {"orders": orders, "log": self.log, "entries": self.entries, "accounts": accounts,
                "check": self.money_check(), "commission_pct": COMMISSION_PCT}


def money(cents):
    sign_, cents = "-" if cents < 0 else "", abs(cents)
    return f"{sign_}${cents // 100:,}.{cents % 100:02d}"


def run(steps, safe=True):
    r = Run(safe)
    for s in steps:
        r.step(s)
    return r.view()
