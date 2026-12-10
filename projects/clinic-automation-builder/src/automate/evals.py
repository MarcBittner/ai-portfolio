"""Checks run live on the page, with no model involved."""
from __future__ import annotations

from . import builder, catalog, engine

RULE = {"trigger": "appointment.no_show", "conditions": [],
        "actions": [{"type": "send_sms", "template": "reschedule"}, {"type": "create_task", "assignee": "front-desk"}]}
MONEY = {"trigger": "payment.failed", "conditions": [], "actions": [{"type": "retry_charge"}]}
LOOP = {"trigger": "tag.added", "conditions": [], "actions": [{"type": "add_tag", "tag": "follow-up"}]}

BAD_DRAFTS = [
    ("invented trigger", {"trigger": "patient.sneezed", "actions": [{"type": "send_sms", "template": "welcome"}]}),
    ("invented action", {"trigger": "payment.failed", "actions": [{"type": "send_to_collections"}]}),
    ("invented template", {"trigger": "payment.failed", "actions": [{"type": "send_sms", "template": "threaten"}]}),
    ("field from another trigger", {"trigger": "payment.failed", "conditions": [{"field": "score", "op": "at_least", "value": 3}],
                                    "actions": [{"type": "retry_charge"}]}),
    ("no actions", {"trigger": "payment.failed", "actions": []}),
]


def run() -> dict:
    rows = []

    def check(group: str, name: str, passed: bool) -> None:
        rows.append({"group": group, "name": name, "passed": bool(passed)})

    e, r = engine.start(RULE, "duplicate")
    check("Delivery", "three copies of one webhook send one text", len(e.provider.effects) == 2 and len(e.runs) == 1)
    e, r = engine.start(RULE, "rate_limit")
    check("Delivery", "rate limit: waits as told, sends once", r.status == "completed" and r.clock >= 60 and len(e.provider.effects) == 2)
    e, r = engine.start(RULE, "crash")
    check("Delivery", "worker crash after send: no second text", r.status == "completed" and len(e.provider.effects) == 2)
    e, r = engine.start(RULE, "outage")
    check("Failure", "outage: stops, says so, sends nothing", r.status == "needs_attention" and not e.provider.effects)
    e.retry(r.id)
    check("Failure", "retry after outage finishes each step once", r.status == "completed" and len(e.provider.effects) == 2)
    e, r = engine.start(MONEY, "normal")
    check("Approval", "no card is charged before a person approves", r.status == "needs_approval" and not e.provider.effects)
    e.decide(r.id, False)
    check("Approval", "declined means never charged", not e.provider.effects)
    e, r = engine.start(LOOP, "normal")
    check("Safety", "a rule that triggers itself is cut off", len(e.runs) <= engine.MAX_CHAIN)
    for name, bad in BAD_DRAFTS:
        check("Draft checker", f"rejects {name}", catalog.validate(bad))
    for text in ("When a client misses a session, refund them", "When a form is submitted, prescribe a refill"):
        check("Draft checker", f"refuses: {text}", builder.draft(text, use_model=False)["status"] == "refused")
    return {"passed": sum(r["passed"] for r in rows), "total": len(rows), "rows": rows}
