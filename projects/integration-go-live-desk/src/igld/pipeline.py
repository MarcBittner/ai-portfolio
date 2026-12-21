"""Middleware between the OMS webhook stream and the ERP and TMS REST APIs."""

import hmac

from igld import sim

POLICIES = {
    "naive": "Process in arrival order, no signature check, no dedupe, no retry.",
    "hardened": "Verify signature, dedupe by event id, hold early events, retry with backoff, dead-letter the rest.",
}
REQUIRED = ("id", "sku", "qty", "total", "currency")
RETRY_BUDGET = 4
BACKOFF_MS = (200, 400, 800)


class Erp:
    """REST target. In the outage scenario the first calls fail with 503, then 429 with Retry-After."""

    def __init__(self, outage: bool):
        self.plan = [503, 503, 429] if outage else []
        self.calls = 0
        self.orders: list[dict] = []

    def post_order(self, o: dict) -> tuple[int, int]:
        self.calls += 1
        if self.plan:
            code = self.plan.pop(0)
            return code, (2000 if code == 429 else 0)
        miss = [f for f in REQUIRED if f not in o]
        if miss:
            return 422, 0
        self.orders.append(o)
        return 201, 0


def _expected_sig(e: dict) -> str:
    return sim.sign(f"{e['id']}|{e['order']}|{e['seq']}|{e['type']}")


def _deliver(erp: Erp, o: dict, retry: bool, clock: list[int]) -> tuple[bool, str, int]:
    attempts = 0
    while True:
        attempts += 1
        code, retry_after = erp.post_order(o)
        if code == 201:
            return True, "delivered", attempts
        if not retry or code == 422 or attempts >= RETRY_BUDGET:
            return False, f"ERP {code}", attempts
        clock[0] += max(retry_after, BACKOFF_MS[attempts - 1])


def run(scenario: str, policy: str) -> dict:
    hardened = policy == "hardened"
    erp = Erp(scenario == "erp-outage")
    tms: list[dict] = []
    seen: set[str] = set()
    held: dict[str, list[dict]] = {}
    created: set[str] = set()
    log: list[dict] = []
    dlq: list[dict] = []
    clock = [0]

    def note(e, outcome, detail="", attempts=1):
        log.append({"event": e["id"], "type": e["type"], "order": e["order"], "outcome": outcome, "detail": detail, "attempts": attempts})

    def ship(e):
        if e["order"] in created:
            tms.append(e["payload"])
            note(e, "delivered", "TMS shipment created")
            return
        note(e, "dead-lettered" if hardened else "lost", "TMS rejected: unknown order")
        if hardened:
            dlq.append({"event": e["id"], "reason": "TMS rejected: unknown order"})

    for e in sim.events(scenario):
        if hardened and not hmac.compare_digest(e["sig"], _expected_sig(e)):
            note(e, "dead-lettered", "signature mismatch")
            dlq.append({"event": e["id"], "reason": "signature mismatch"})
            continue
        if hardened and e["id"] in seen:
            note(e, "skipped", "duplicate event id")
            continue
        seen.add(e["id"])
        if e["type"] == "order.created":
            ok, detail, attempts = _deliver(erp, e["payload"], hardened, clock)
            if ok:
                created.add(e["order"])
                note(e, "delivered", "ERP sales order created", attempts)
                for h in held.pop(e["order"], []):
                    ship(h)
            else:
                note(e, "dead-lettered" if hardened else "lost", detail, attempts)
                if hardened:
                    dlq.append({"event": e["id"], "reason": detail if "422" not in detail else "missing required field"})
        elif hardened and e["order"] not in created:
            held.setdefault(e["order"], []).append(e)
            note(e, "held", "waiting for order.created")
        else:
            ship(e)

    for evs in held.values():
        for e in evs:
            dlq.append({"event": e["id"], "reason": "shipment without order"})

    erp_ids = [o["id"] for o in erp.orders]
    dup = len(erp_ids) - len(set(erp_ids))
    return {
        "scenario": scenario, "policy": policy, "log": log, "dlq": dlq, "virtual_wait_ms": clock[0], "erp_calls": erp.calls,
        "reconciliation": {
            "orders_expected": 10, "orders_in_erp": len(set(erp_ids)), "duplicate_orders_in_erp": dup,
            "shipments_expected": 10, "shipments_in_tms": len(tms), "dead_lettered": len(dlq),
            "balanced": len(set(erp_ids)) == 10 and len(tms) == 10 and dup == 0 and not dlq,
        },
    }
