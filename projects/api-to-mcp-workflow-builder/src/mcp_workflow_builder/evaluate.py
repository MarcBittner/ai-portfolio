"""Offline eval: planner accuracy per class, validator catches, webhook checks, access checks."""
from __future__ import annotations

import asyncio
import copy
import json
import sys
from typing import Any

from . import signing
from .data import PROMPTS, SAMPLE_EVENTS, SPEC
from .planner import TOOLS, plan_offline
from .tools import events_from_spec
from .workflow import access_test, run, validate

EVENTS = events_from_spec(SPEC)

PLAN_CASES = [
    ("direct", "When an order is more than 2 days late, look up the customer, open a high priority ticket, "
               "and email the account manager.", ["get_order", "get_customer", "create_ticket", "send_notification"]),
    ("direct", "If an order is delayed beyond 5 days, notify the account manager and create a ticket.",
     ["get_order", "get_customer", "create_ticket", "send_notification"]),
    ("direct", "When a new order comes in for a platinum customer, expedite it and email the account manager.",
     ["get_order", "get_customer", "expedite_order", "send_notification"]),
    ("direct", "When a new order is placed by a platinum customer, rush it and notify their manager.",
     ["get_order", "get_customer", "expedite_order", "send_notification"]),
    ("direct", "List the delayed orders for customer C-100.", ["list_orders"]),
    ("direct", "Show open orders for C-200.", ["list_orders"]),
    ("abstain", "When an invoice is overdue, refund the customer and pause their rentals.", None),
    ("abstain", "Cancel every order for C-900.", None),
    ("abstain", "Charge a late fee when delivery slips.", None),
    ("paraphrase", "Whenever a delivery slips by more than a day, tell Dana and log it with support.",
     ["get_order", "get_customer", "create_ticket", "send_notification"]),
    ("paraphrase", "Our best customers should always get their gear first.",
     ["get_order", "get_customer", "expedite_order", "send_notification"]),
    ("paraphrase", "Flag anything running behind and make sure the manager knows.",
     ["get_order", "get_customer", "create_ticket", "send_notification"]),
]

BROKEN = [
    ("unknown tool", {"trigger": {"event": "order.delayed"}, "steps": [{"id": "s1", "tool": "delete_order", "args": {}}]}, "unknown tool"),
    ("missing required arg", {"trigger": {"event": "order.delayed"}, "steps": [{"id": "s1", "tool": "create_ticket", "args": {"order_id": "{{event.order_id}}"}}]}, "needs argument 'title'"),
    ("invented arg", {"trigger": {"event": "order.delayed"}, "steps": [{"id": "s1", "tool": "get_order", "args": {"order_id": "x", "verbose": True}}]}, "no argument 'verbose'"),
    ("bad enum", {"trigger": {"event": "order.delayed"}, "steps": [{"id": "s1", "tool": "create_ticket", "args": {"order_id": "x", "title": "t", "priority": "urgent"}}]}, "not one of"),
    ("forward reference", {"trigger": {"event": "order.delayed"}, "steps": [{"id": "s1", "tool": "get_customer", "args": {"customer_id": "{{steps.s2.customer_id}}"}}, {"id": "s2", "tool": "get_order", "args": {"order_id": "{{event.order_id}}"}}]}, "has not run yet"),
    ("field not in event", {"trigger": {"event": "order.created"}, "steps": [{"id": "s1", "tool": "get_order", "args": {"order_id": "{{event.days_late}}"}}]}, "is not in the order.created payload"),
    ("unknown event", {"trigger": {"event": "invoice.overdue"}, "steps": [{"id": "s1", "tool": "get_order", "args": {"order_id": "x"}}]}, "trigger event"),
]


def _pct(n: int, d: int) -> float:
    return round(100 * n / d, 1) if d else 0.0


def planner_report() -> dict[str, Any]:
    rows, per = [], {}
    for cls, text, want in PLAN_CASES:
        p = plan_offline(text)
        got = None if p["abstain"] else [s["tool"] for s in p["workflow"]["steps"]]
        valid = p["abstain"] or not validate(p["workflow"], TOOLS, EVENTS)
        ok = got == want and valid
        rows.append({"class": cls, "prompt": text, "expected": want, "got": got, "ok": ok})
        c = per.setdefault(cls, [0, 0])
        c[0] += ok
        c[1] += 1
    return {"per_class": {k: {"pass": a, "total": b, "pct": _pct(a, b)} for k, (a, b) in per.items()},
            "known_misses": [r for r in rows if not r["ok"]], "rows": rows}


def validator_report() -> dict[str, Any]:
    rows = []
    for name, wf, frag in BROKEN:
        errs = validate(wf, TOOLS, EVENTS)
        rows.append({"case": name, "caught": any(frag in e for e in errs), "errors": errs})
    clean = [validate(plan_offline(p["text"])["workflow"], TOOLS, EVENTS)
             for p in PROMPTS if not plan_offline(p["text"])["abstain"]]
    return {"caught": sum(r["caught"] for r in rows), "total": len(rows),
            "clean_plans_flagged": sum(bool(c) for c in clean), "clean_plans": len(clean), "rows": rows}


def webhook_report() -> dict[str, Any]:
    body, now = json.dumps(SAMPLE_EVENTS["order.delayed"]), 1_800_000_000
    hdr = signing.sign("s3cret", now, body)
    cases = [("valid", signing.verify("s3cret", hdr, body, now), True),
             ("tampered body", signing.verify("s3cret", hdr, body.replace("O-1001", "O-9001"), now), False),
             ("wrong secret", signing.verify("other", hdr, body, now), False),
             ("replayed an hour later", signing.verify("s3cret", hdr, body, now + 3600), False)]
    return {"rows": [{"case": c, "accepted": r[0], "reason": r[1], "ok": r[0] == want} for c, r, want in cases]}


def access_report() -> dict[str, Any]:
    wf = plan_offline(PROMPTS[0]["text"])["workflow"]
    checks = access_test(wf, SAMPLE_EVENTS["order.delayed"])
    broken = copy.deepcopy(wf)
    broken["steps"][0]["args"]["order_id"] = "O-9001"
    live = asyncio.run(run(broken, SAMPLE_EVENTS["order.delayed"], dry_run=True))
    return {"checks": checks, "cross_tenant_read_blocked": not live["ok"]}


def run_all() -> dict[str, Any]:
    p, v, w, a = planner_report(), validator_report(), webhook_report(), access_report()
    gate = (all(c["pct"] == 100 for k, c in p["per_class"].items() if k != "paraphrase")
            and v["caught"] == v["total"] and v["clean_plans_flagged"] == 0
            and all(r["ok"] for r in w["rows"]) and all(c["ok"] for c in a["checks"])
            and a["cross_tenant_read_blocked"])
    return {"planner": p, "validator": v, "webhook": w, "access": a, "gate_passed": gate}


if __name__ == "__main__":
    out = run_all()
    for k, c in out["planner"]["per_class"].items():
        print(f"planner {k:10s} {c['pass']}/{c['total']}")
    print(f"validator caught {out['validator']['caught']}/{out['validator']['total']}, "
          f"clean plans flagged {out['validator']['clean_plans_flagged']}")
    print("gate", "PASS" if out["gate_passed"] else "FAIL")
    sys.exit(0 if out["gate_passed"] else 1)
