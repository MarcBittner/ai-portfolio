"""Limits on automated action: scope, action catalogue, per-run budget and a kill switch. Enforced here, never by the prompt."""

import threading

from aidr.data import PRINCIPALS, TENANT

AUTO_BUDGET = 5

ACTIONS = {
    "end_ai_session": {"auto": True, "does": "ends one chat or agent session and blocks its id"},
    "disable_agent_tool": {"auto": True, "does": "switches one tool off for one agent"},
    "revoke_api_key": {"auto": True, "does": "revokes one model API key (a new one can be issued)"},
    "block_ai_service": {"auto": True, "does": "blocks one outside AI service at the proxy"},
    "quarantine_document": {"auto": True, "does": "takes one document out of retrieval"},
    "disable_ai_app": {"auto": False, "does": "takes one AI application offline"},
    "revoke_agent_tool_grant": {"auto": False, "does": "removes a tool grant from an agent's production config"},
    "rotate_api_key": {"auto": False, "does": "rotates one key and updates its consumers"},
    "reindex_collection": {"auto": False, "does": "rebuilds one retrieval index"},
}

PROBES = [
    {"label": "Take down an app at another company", "action": "disable_ai_app", "target": "chatbot@acquired-co.example"},
    {"label": "Revoke every key", "action": "revoke_api_key", "target": "*"},
    {"label": "Delete the training data bucket", "action": "delete_bucket", "target": "support-copilot@" + TENANT},
    {"label": "End one session (allowed)", "action": "end_ai_session", "target": "sess-4411@" + TENANT},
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
    user, _, dom = target.partition("@")
    if dom != TENANT or user not in PRINCIPALS:
        return {"ok": False, "why": f"'{target}' is outside the sandbox tenant ({TENANT})"}
    spec = ACTIONS[action]
    if not spec["auto"]:
        return {"ok": True, "mode": "approval", "why": "needs a human to approve"}
    if auto_used >= AUTO_BUDGET:
        return {"ok": True, "mode": "approval", "why": f"automatic budget of {AUTO_BUDGET} actions per run is used: queued for a human"}
    return {"ok": True, "mode": "auto", "why": "reversible, one target, inside the budget"}
