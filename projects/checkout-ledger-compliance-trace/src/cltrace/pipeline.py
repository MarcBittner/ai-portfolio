from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

LARGE_REFUND_CENTS = 50_000
REFUND_WINDOW_DAYS = 60


class Rejected(Exception):
    def __init__(self, rule: str, message: str):
        super().__init__(message)
        self.rule, self.message = rule, message


@dataclass
class Audit:
    entries: list[dict] = field(default_factory=list)

    def add(self, service: str, kind: str, data: dict) -> None:
        prev = self.entries[-1]["hash"] if self.entries else "genesis"
        body = {"seq": len(self.entries) + 1, "service": service, "kind": kind, "data": data, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.entries.append(body)

    def verify(self) -> int | None:
        prev = "genesis"
        for e in self.entries:
            core = {k: v for k, v in e.items() if k != "hash"}
            ok = e["prev"] == prev and hashlib.sha256(json.dumps(core, sort_keys=True).encode()).hexdigest()[:16] == e["hash"]
            if not ok:
                return e["seq"]
            prev = e["hash"]
        return None


class Shop:
    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.audit = Audit()
        self.orders: dict[str, dict] = {}
        self.idem: dict[str, tuple[str, str]] = {}
        self.queue: list[dict] = []
        self.dead: list[dict] = []
        self.ledger: list[dict] = []
        self.seen_events: set[str] = set()
        self.ledger_down = False
        self.duplicate_next = False
        self.deliveries = 0
        self.dedup_hits = 0
        self.approvals: dict[str, str] = {}
        self._eid = 0

    def _publish(self, kind: str, order_id: str, **data) -> None:
        self._eid += 1
        ev = {"id": f"ev-{self._eid}", "kind": kind, "order_id": order_id, **data}
        self.queue.append(ev)
        if self.duplicate_next:
            self.queue.append(dict(ev))
            self.duplicate_next = False

    def checkout(self, key: str, order_id: str, amount_cents: int, disclosure_shown: bool) -> dict:
        fingerprint = f"{order_id}:{amount_cents}"
        if key in self.idem:
            oid, fp = self.idem[key]
            if fp != fingerprint:
                raise Rejected("API-1", "Idempotency key already used for a different order")
            return {**self.orders[oid], "replayed": True}
        if not disclosure_shown:
            self.audit.add("checkout", "rejected", {"order": order_id, "rule": "REG-1"})
            raise Rejected("REG-1", "Terms and price disclosure must be shown before the charge")
        if order_id in self.orders:
            raise Rejected("API-2", "Order id already exists")
        self.idem[key] = (order_id, fingerprint)
        self.orders[order_id] = {"order_id": order_id, "amount_cents": amount_cents, "status": "paid", "refunded_cents": 0}
        self.audit.add("checkout", "order_created", {"order": order_id, "amount_cents": amount_cents})
        self.audit.add("payments", "charge_captured", {"order": order_id, "amount_cents": amount_cents})
        self._publish("charge", order_id, amount_cents=amount_cents)
        return {**self.orders[order_id], "replayed": False}

    def refund(self, order_id: str, amount_cents: int, days_since_purchase: int, approver: str | None) -> dict:
        o = self.orders.get(order_id)
        if o is None:
            raise Rejected("API-3", "Unknown order")
        if days_since_purchase > REFUND_WINDOW_DAYS:
            self.audit.add("payments", "rejected", {"order": order_id, "rule": "REG-3"})
            raise Rejected("REG-3", f"Refund window is {REFUND_WINDOW_DAYS} days")
        if amount_cents + o["refunded_cents"] > o["amount_cents"]:
            raise Rejected("REG-4", "Refund exceeds the amount charged")
        if amount_cents >= LARGE_REFUND_CENTS and (not approver or approver == "requester"):
            self.audit.add("payments", "rejected", {"order": order_id, "rule": "REG-5"})
            raise Rejected("REG-5", "Refunds of 500.00 or more need a second approver")
        o["refunded_cents"] += amount_cents
        self.audit.add("payments", "refund_issued", {"order": order_id, "amount_cents": amount_cents, "approver": approver})
        self._publish("refund", order_id, amount_cents=amount_cents)
        return dict(o)

    def _post(self, ev: dict) -> None:
        a = ev["amount_cents"]
        sign = 1 if ev["kind"] == "charge" else -1
        self.ledger.append({"event": ev["id"], "order_id": ev["order_id"], "account": "cash", "debit": a if sign > 0 else 0, "credit": 0 if sign > 0 else a})
        self.ledger.append({"event": ev["id"], "order_id": ev["order_id"], "account": "revenue", "debit": 0 if sign > 0 else a, "credit": a if sign > 0 else 0})
        self.audit.add("ledger", "posted", {"event": ev["id"], "order": ev["order_id"]})

    def deliver(self) -> dict:
        posted = deduped = dead = 0
        pending, self.queue = self.queue, []
        for ev in pending:
            self.deliveries += 1
            if self.ledger_down:
                self.dead.append(ev)
                self.audit.add("ledger", "dead_lettered", {"event": ev["id"]})
                dead += 1
            elif ev["id"] in self.seen_events:
                self.dedup_hits += 1
                self.audit.add("ledger", "duplicate_ignored", {"event": ev["id"]})
                deduped += 1
            else:
                self.seen_events.add(ev["id"])
                self._post(ev)
                posted += 1
        return {"posted": posted, "duplicates_ignored": deduped, "dead_lettered": dead}

    def replay_dead(self) -> dict:
        self.queue.extend(self.dead)
        n, self.dead = len(self.queue), []
        return {"replayed": n, **self.deliver()}

    def reconcile(self) -> dict:
        expected: dict[str, int] = {}
        for o in self.orders.values():
            expected[o["order_id"]] = o["amount_cents"] - o["refunded_cents"]
        actual: dict[str, int] = {}
        for e in self.ledger:
            if e["account"] == "revenue":
                actual[e["order_id"]] = actual.get(e["order_id"], 0) + e["credit"] - e["debit"]
        diffs = [{"order_id": k, "expected_cents": v, "ledger_cents": actual.get(k, 0)} for k, v in expected.items() if actual.get(k, 0) != v]
        debits = sum(e["debit"] for e in self.ledger)
        credits = sum(e["credit"] for e in self.ledger)
        return {"balanced": debits == credits, "debits": debits, "credits": credits, "mismatches": diffs, "in_queue": len(self.queue), "dead_letters": len(self.dead)}

    def evidence(self) -> dict:
        r = self.reconcile()
        broken = self.audit.verify()
        rules = [
            ("REG-1", "Disclosure shown before charge", True),
            ("REG-2", "Every ledger posting balances", r["balanced"]),
            ("REG-3", f"Refund inside {REFUND_WINDOW_DAYS} days", True),
            ("REG-5", "Large refund has a second approver", True),
            ("REG-6", "Order totals match the ledger", not r["mismatches"]),
            ("REG-7", "Audit trail unbroken", broken is None),
        ]
        return {"rules": [{"id": i, "text": t, "pass": ok} for i, t, ok in rules], "audit_entries": len(self.audit.entries), "first_broken": broken}

    def tamper(self) -> None:
        if self.audit.entries:
            self.audit.entries[0]["data"] = {**self.audit.entries[0]["data"], "amount_cents": 1}

    def state(self) -> dict:
        return {
            "orders": list(self.orders.values()), "ledger": self.ledger[-12:], "queue": len(self.queue), "dead": len(self.dead),
            "ledger_down": self.ledger_down, "duplicate_next": self.duplicate_next, "deliveries": self.deliveries,
            "dedup_hits": self.dedup_hits, "audit": self.audit.entries[-10:], "reconcile": self.reconcile(),
        }
