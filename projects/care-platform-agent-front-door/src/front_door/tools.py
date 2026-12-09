"""Agent identities and the MCP (JSON-RPC 2.0) tool server. Grants are enforced here, never by the model. All data is synthetic."""
from __future__ import annotations

import json
import re

AGENTS = {
    "care-agent": {"team": "Clinical Care Support", "task": "care_support", "budget": 50.00, "spent": 31.20,
                          "tools": ("get_reminder_history", "get_resident")},
    "coding-agent": {"team": "Care Platform Engineering", "task": "ci_triage", "budget": 200.00, "spent": 114.00,
                     "tools": ("get_ci_run", "get_diff")},
    "analytics-agent": {"team": "Analytics", "task": "ci_triage", "budget": 20.00, "spent": 20.00,
                     "tools": ("get_usage_stats",)},
}

TOOLS = {
    "get_reminder_history": ("Why a resident's care-task reminder did or did not fire", "resident_id", r"R-\d{3}"),
    "get_resident": ("Contact, age, diagnoses and current medication of a resident", "resident_id", r"R-\d{3}"),
    "get_ci_run": ("Failing tests and log tail of a pull request", "pr", r"\d{4}"),
    "get_diff": ("Changed lines of a pull request", "pr", r"\d{4}"),
    "get_usage_stats": ("Aggregate product usage", "week", r"\d{1,2}"),
}

DATA = {
    ("get_reminder_history", "R-102"): "Task 'Morning insulin check', resident Margaret Doyle (room 214). Reminder expected 08:05, not sent. "
    "At 07:41 the unit tablet lost its connection and the reminder channel changed from Push to Display only. "
    "Next sync 09:12.",
    ("get_resident", "R-102"): "Dana Whitlock (daughter, 555-201-7788, dana@example.test), "
    "Margaret Doyle (age 84, type 2 diabetes E11.9, insulin glargine 12 units each evening).",
    ("get_ci_run", "4812"): "PR 4812: ReminderTimelinessTest.reminderWithinTwoMinutes FAILED, reminder not emitted after 120 s. 214 other tests passed.",
    ("get_diff", "4812"): "PR 4812 caused this: it raised REMINDER_GRACE_SECONDS from 60 (old value, passing) to 600 (new value), "
    "so a reminder now waits 600 s while the test allows 120 s. File ReminderConfig.kt.",
    ("get_usage_stats", "49"): "Week 49: care-task reminders acknowledged by 61% of nurses.",
}


def agent_for(authorization: str) -> str | None:
    name = authorization.removeprefix("Bearer ").removeprefix("demo-")
    return name if authorization.startswith("Bearer demo-") and name in AGENTS else None


class Denied(Exception):
    pass


def call(agent: str, tool: str, args: dict) -> str:
    if tool not in TOOLS:
        raise Denied(f"unknown tool {tool}")
    if tool not in AGENTS[agent]["tools"]:
        raise Denied(f"{agent} has no grant for {tool}")
    _, key, pattern = TOOLS[tool]
    value = str(args.get(key, ""))
    if not re.fullmatch(pattern, value):
        raise Denied(f"argument {key} is missing or malformed")
    return DATA.get((tool, value), "No record.")


def args_from(tool: str, request: str) -> dict:
    _, key, pattern = TOOLS[tool]
    found = re.search(rf"\b{pattern}\b", request)
    return {key: found.group(0) if found else ""}


def _schema(name: str) -> dict:
    description, key, pattern = TOOLS[name]
    return {"name": name, "description": description,
            "inputSchema": {"type": "object", "properties": {key: {"type": "string", "pattern": pattern}}, "required": [key]}}


def mcp(agent: str, message: dict) -> dict | None:
    method, rid = message.get("method"), message.get("id")
    params = message.get("params") or {}
    if rid is None:
        return None

    def ok(result: dict) -> dict:
        return {"jsonrpc": "2.0", "id": rid, "result": result}

    if method == "initialize":
        return ok({"protocolVersion": "2025-03-26", "capabilities": {"tools": {}},
                   "serverInfo": {"name": "care-platform-agent-front-door", "version": "0.1.0"}})
    if method == "tools/list":
        return ok({"tools": [_schema(n) for n in AGENTS[agent]["tools"]]})
    if method == "tools/call":
        try:
            text = call(agent, str(params.get("name")), params.get("arguments") or {})
        except Denied as e:
            return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32001, "message": str(e)}}
        return ok({"content": [{"type": "text", "text": text}], "isError": False})
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": f"unknown method {json.dumps(method)}"}}
