"""Tool schemas in the Anthropic `tools` format, and the policy that decides in code
whether a requested call runs, waits for a person, or is refused."""
from __future__ import annotations

from .data import USERS


def _tool(tool: str, description: str, **props: str) -> dict:
    return {"name": tool, "description": description,
            "input_schema": {"type": "object", "properties": {k: {"type": "string", "description": v} for k, v in props.items()},
                             "required": list(props), "additionalProperties": False}}


TOOLS = [
    _tool("search_knowledge", "Search knowledge articles the caller is allowed to read.", query="search text"),
    _tool("lookup_ci", "Read a configuration item from the CMDB.", name="configuration item name"),
    _tool("add_work_note", "Add a work note to the current incident.", number="incident number", note="text"),
    _tool("reset_mfa", "Reset a user's multi-factor registration.", user_name="user to reset"),
    _tool("restart_service", "Restart a service through a change request.", ci="configuration item name"),
    _tool("close_incident", "Resolve the current incident.", number="incident number", close_notes="text"),
    _tool("finish", "Report the structured outcome. Call this last.",
          outcome="resolved_with_guidance | awaiting_approval | escalated", summary="one or two sentences",
          citations="comma-separated article ids, or empty"),
]

RISK = {"search_knowledge": "read", "lookup_ci": "read", "add_work_note": "low", "finish": "read",
        "reset_mfa": "high", "restart_service": "high", "close_incident": "high"}
APPROVER_ROLE = {"reset_mfa": "desk_approver", "restart_service": "change_approver", "close_incident": "desk_approver"}


def validate(name: str, args: dict) -> str:
    spec = next((t for t in TOOLS if t["name"] == name), None)
    if spec is None:
        return f"'{name}' is not a tool this agent has"
    want = spec["input_schema"]["required"]
    if sorted(args) != sorted(want) or not all(isinstance(args[k], str) for k in want):
        return f"arguments for {name} must be exactly: {', '.join(want)}"
    return ""


def decide(name: str, args: dict, incident: dict) -> tuple[str, str]:
    """Return ('allow' | 'approval' | 'deny', reason)."""
    bad = validate(name, args)
    if bad:
        return "deny", bad
    if name == "reset_mfa" and args["user_name"] != incident["caller"]:
        return "deny", f"only the caller of this incident ({incident['caller']}) can be reset"
    if name == "restart_service" and args["ci"] != incident["cmdb_ci"]:
        return "deny", "the service is not the configuration item on this incident"
    if name in ("add_work_note", "close_incident") and args["number"] != incident["number"]:
        return "deny", "the agent may only write to the incident it is working on"
    if RISK[name] == "high":
        return "approval", f"high-impact action, needs a {APPROVER_ROLE[name].replace('_', ' ')}"
    return "allow", "read only" if RISK[name] == "read" else "low-impact write"


def can_approve(user: str, name: str, incident: dict) -> str:
    """Empty string when the approval is allowed, otherwise the reason it is not."""
    if user == incident["caller"]:
        return "the caller cannot approve an action on their own incident"
    if APPROVER_ROLE[name] not in USERS.get(user, {}).get("roles", []):
        return f"{user} does not hold the {APPROVER_ROLE[name]} role"
    return ""


def table_api(name: str, args: dict, incident: dict) -> dict | None:
    """The ServiceNow REST request the call maps to. It is shown, never sent."""
    inc = f"/api/now/table/incident/{incident['sys_id']}"
    if name == "add_work_note":
        return {"method": "PATCH", "path": inc, "body": {"work_notes": args["note"]}}
    if name == "close_incident":
        return {"method": "PATCH", "path": inc, "body": {"state": "6", "close_code": "Solved (Permanently)", "close_notes": args["close_notes"]}}
    if name == "restart_service":
        return {"method": "POST", "path": "/api/now/table/change_request",
                "body": {"type": "emergency", "cmdb_ci": args["ci"], "short_description": f"Restart {args['ci']}", "parent": incident["sys_id"]}}
    if name == "reset_mfa":
        return {"method": "POST", "path": "/api/now/table/sc_task",
                "body": {"short_description": f"Reset multi-factor registration for {args['user_name']}", "parent": incident["sys_id"]}}
    return None
