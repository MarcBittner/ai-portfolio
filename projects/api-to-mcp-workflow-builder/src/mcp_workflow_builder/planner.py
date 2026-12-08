"""Prompt -> workflow. The offline planner is template-and-slot based; a model plan is only used if it validates."""
from __future__ import annotations

import json
import re
from typing import Any

from . import llm
from .data import SPEC
from .tools import events_from_spec, tools_from_spec

TOOLS = tools_from_spec(SPEC)
EVENTS = events_from_spec(SPEC)

TEMPLATES = [
    {"id": "late-escalation", "needs": [("late", "delayed", "behind"), ("ticket", "escalat", "email", "notify")],
     "event": "order.delayed"},
    {"id": "tier-expedite", "needs": [("new order", "comes in", "placed", "arrives"), ("expedite", "priority", "rush")],
     "event": "order.created"},
    {"id": "lookup", "needs": [("list", "show", "find", "which")], "event": None},
]
ABSTAIN_WORDS = ("refund", "invoice", "pause", "cancel", "charge", "payment", "delete")


def _has(text: str, group: tuple[str, ...]) -> bool:
    return any(w in text for w in group)


def _slots(text: str) -> dict[str, Any]:
    days = re.search(r"(?:more than|over|beyond|at least)\s+(\d+)\s*day", text)
    cust = re.search(r"\bC-\d+\b", text, re.I)
    tier = re.search(r"\b(platinum|top[- ]tier)\b", text)
    return {"days": int(days.group(1)) if days else None,
            "customer": cust.group(0).upper() if cust else None,
            "tier": "platinum" if tier else None,
            "status": "delayed" if "delayed" in text or "late" in text else "open"}


def _template(tid: str, s: dict[str, Any]) -> dict[str, Any]:
    if tid == "late-escalation":
        return {"name": "Late order escalation", "trigger": {"event": "order.delayed"},
                "when": {"ref": "event.days_late", "op": ">", "value": s["days"] if s["days"] is not None else 2},
                "steps": [
                    {"id": "s1", "tool": "get_order", "args": {"order_id": "{{event.order_id}}"}},
                    {"id": "s2", "tool": "get_customer", "args": {"customer_id": "{{steps.s1.customer_id}}"}},
                    {"id": "s3", "tool": "create_ticket", "args": {
                        "order_id": "{{event.order_id}}", "priority": "high",
                        "title": "Order {{event.order_id}} is {{event.days_late}} days late"}},
                    {"id": "s4", "tool": "send_notification", "args": {
                        "to": "{{steps.s2.manager_email}}", "subject": "Late order {{event.order_id}}",
                        "body": "{{steps.s2.name}} has an order {{event.days_late}} days late. A high priority ticket is open."}},
                ]}
    if tid == "tier-expedite":
        return {"name": "Top-tier order fast lane", "trigger": {"event": "order.created"},
                "steps": [
                    {"id": "s1", "tool": "get_order", "args": {"order_id": "{{event.order_id}}"}},
                    {"id": "s2", "tool": "get_customer", "args": {"customer_id": "{{steps.s1.customer_id}}"}},
                    {"id": "s3", "tool": "expedite_order",
                     "when": {"ref": "steps.s2.tier", "op": "==", "value": s["tier"] or "platinum"},
                     "args": {"order_id": "{{event.order_id}}", "reason": "{{steps.s2.tier}} customer"}},
                    {"id": "s4", "tool": "send_notification",
                     "when": {"ref": "steps.s2.tier", "op": "==", "value": s["tier"] or "platinum"},
                     "args": {"to": "{{steps.s2.manager_email}}", "subject": "Fast lane: {{event.order_id}}",
                              "body": "{{steps.s2.name}} placed {{event.order_id}} and it was expedited."}},
                ]}
    args: dict[str, Any] = {"status": s["status"]}
    if s["customer"]:
        args["customer_id"] = s["customer"]
    return {"name": "Order look-up", "trigger": {"event": "order.created"},
            "steps": [{"id": "s1", "tool": "list_orders", "args": args}]}


def plan_offline(prompt: str) -> dict[str, Any]:
    text = prompt.lower()
    if any(w in text for w in ABSTAIN_WORDS):
        words = [w for w in ABSTAIN_WORDS if w in text]
        return {"workflow": None, "abstain": True,
                "reason": f"Nothing in this API covers {', '.join(words)}; the tools are order, customer, "
                          "ticket and notification operations. Raised as a product gap instead of guessing.",
                "gap": {"id": "missing:" + words[0], "where": "paths",
                        "gap": f"Customer asked for a workflow that needs a {words[0]} operation; none exists.",
                        "ask": f"Expose {words[0]} in the API, or confirm it should stay out of automations."}}
    for t in TEMPLATES:
        if all(_has(text, g) for g in t["needs"]):
            return {"workflow": _template(t["id"], _slots(text)), "abstain": False, "template": t["id"]}
    return {"workflow": None, "abstain": True,
            "reason": "No workflow pattern matched. Rephrase with a trigger (an order is late, a new order "
                      "comes in) and the actions you want.", "gap": None}


def _system() -> str:
    tools = "; ".join(f"{t['name']}({', '.join(t['inputSchema']['properties'])})" for t in TOOLS)
    events = "; ".join(f"{e}({', '.join(p)})" for e, p in EVENTS.items())
    return ("Reply with JSON only: {\"name\":str,\"trigger\":{\"event\":str},\"steps\":[{\"id\":\"s1\","
            "\"tool\":str,\"args\":{}}]}. Use only these tools: " + tools + ". Events: " + events +
            ". Args may reference {{event.field}} or {{steps.s1.field}}.")


def extract_json(text: str) -> dict[str, Any] | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        out = json.loads(m.group(0))
    except ValueError:
        return None
    return out if isinstance(out, dict) else None


def plan_model(prompt: str, visitor: str = "") -> tuple[dict[str, Any] | None, llm.Reply | None]:
    reply = llm.chat(_system(), prompt, visitor, max_tokens=350)
    return (extract_json(reply.text) if reply else None), reply
