"""Builds the Jira-Cloud-shaped artifacts a real desk would receive. Nothing is sent."""
from __future__ import annotations

import json

PRIORITY_NAME = {"P1": "Highest", "P2": "High", "P3": "Medium", "P4": "Low"}
TYPE_NAME = {"incident": "Incident", "service_request": "Service request", "change": "Change", "problem": "Problem"}


def automation_rule(tid: str, t: dict) -> dict:
    return {
        "name": f"Route {TYPE_NAME[t['type']]} / {t['service_name'] or 'unrouted'}",
        "trigger": {"type": "issue_created", "project": "SD"},
        "conditions": [
            {"field": "Request Type", "equals": TYPE_NAME[t["type"]]},
            {"field": "Service", "equals": t["service_name"] or "(none)"},
        ],
        "actions": [
            {"set": "Priority", "value": PRIORITY_NAME[t["priority"]]},
            {"set": "Queue", "value": t["queue"]},
            {"set": "SLA", "value": f"first response {t['sla']['first_response_min']}m / resolution {t['sla']['resolution_min']}m"},
            *([{"require": "approval", "group": "CAB"}] if t["needs_cab"] else []),
            {"send_web_request": {"method": "POST", "url": "https://hooks.example.invalid/service-desk", "secret": "stored in the rule vault"}},
        ],
    }


def request_payload(summary: str, t: dict, reporter: str) -> dict:
    return {
        "serviceDeskId": "1", "requestTypeId": TYPE_NAME[t["type"]].lower().replace(" ", "-"),
        "raiseOnBehalfOf": reporter,
        "requestFieldValues": {"summary": summary[:120], "priority": {"name": PRIORITY_NAME[t["priority"]]}},
    }


def webhook_payload(tid: str, summary: str, t: dict) -> dict:
    return {"text": f"[{t['priority']}] {tid} {summary[:80]} -> {t['queue']}", "queue": t["queue"], "sla_first_response_min": t["sla"]["first_response_min"]}


def pretty(x: dict) -> str:
    return json.dumps(x, indent=2)
