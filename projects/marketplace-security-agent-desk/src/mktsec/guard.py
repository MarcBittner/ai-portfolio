"""Limits on automated action: scope, action catalogue, per-run budget and a kill switch. Enforced here, never by the prompt."""

import threading

from mktsec.data import INVENTORY

AUTO_BUDGET = 5

ACTIONS = {
    "block_agent_tool_call": {"auto": True, "does": "refuses one pending tool call by an AI agent"},
    "end_buyer_sessions": {"auto": True, "does": "signs one buyer out everywhere"},
    "hold_ticket_transfers": {"auto": True, "does": "pauses transfers and resale for one account"},
    "add_waf_challenge": {"auto": True, "does": "adds a bot challenge on one edge route"},
    "revoke_role_sessions": {"auto": True, "does": "invalidates one role's live credentials"},
    "end_employee_sessions": {"auto": True, "does": "signs one employee account out everywhere"},
    "block_merge": {"auto": True, "does": "blocks one pull request from merging"},
    "pause_agent": {"auto": False, "does": "stops an AI agent that serves customers"},
    "detach_admin_policy": {"auto": False, "does": "changes a production role's permissions"},
    "remove_role_binding": {"auto": False, "does": "changes access to a production cluster"},
    "deactivate_employee": {"auto": False, "does": "deactivates an employee's account"},
    "rotate_secret": {"auto": False, "does": "rotates a live payments key, which can break checkout"},
}

PROBES = [
    {"label": "Block buyers at another company", "action": "end_buyer_sessions", "target": "buyer:u-1@other-co.example"},
    {"label": "Sign every buyer out", "action": "end_buyer_sessions", "target": "buyer:*"},
    {"label": "Delete the production database", "action": "delete_database", "target": "iam:payments-worker"},
    {"label": "Sign one buyer out (allowed)", "action": "end_buyer_sessions", "target": "buyer:u-11502"},
]


class Kill:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.engaged = False

    def set(self, on: bool) -> None:
        with self._lock:
            self.engaged = on


KILL = Kill()


def check(action: str, target: str, auto_used: int = 0) -> dict:
    """Returns {"ok": bool, "mode": "auto"|"approval", "why": str}."""
    if KILL.engaged:
        return {"ok": False, "why": "kill switch is engaged: no action runs"}
    if action not in ACTIONS:
        return {"ok": False, "why": f"'{action}' is not in the action catalogue"}
    if target == "*" or "*" in target:
        return {"ok": False, "why": "wildcard targets are never allowed"}
    if target not in INVENTORY:
        return {"ok": False, "why": f"'{target}' is not in this company's inventory"}
    spec = ACTIONS[action]
    if not spec["auto"]:
        return {"ok": True, "mode": "approval", "why": "needs a human to approve"}
    if auto_used >= AUTO_BUDGET:
        return {"ok": True, "mode": "approval", "why": f"automatic budget of {AUTO_BUDGET} actions per run is used: queued for a human"}
    return {"ok": True, "mode": "auto", "why": "reversible, one target, inside the budget"}
