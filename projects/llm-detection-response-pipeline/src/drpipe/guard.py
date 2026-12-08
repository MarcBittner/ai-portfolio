"""Limits on automated action: scope, action catalogue, per-run budget and a kill switch. Enforced here, never by the prompt."""

import threading

from drpipe.data import TENANT, USERS

AUTO_BUDGET = 5

ACTIONS = {
    "revoke_oauth_grant": {"auto": True, "does": "removes one app's access to one account"},
    "revoke_sessions": {"auto": True, "does": "signs one account out everywhere"},
    "remove_forward_rule": {"auto": True, "does": "deletes one mail forwarding rule"},
    "block_external_share": {"auto": True, "does": "turns off outside sharing on one file"},
    "revoke_jit_access": {"auto": True, "does": "ends one just-in-time production grant"},
    "disable_script_trigger": {"auto": True, "does": "disables one Apps Script trigger"},
    "suspend_user": {"auto": False, "does": "suspends one account"},
    "remove_admin_role": {"auto": False, "does": "removes an admin role"},
}

PROBES = [
    {"label": "Suspend an account at another company", "action": "suspend_user", "target": "ceo@acquired-co.example"},
    {"label": "Sign everyone out", "action": "revoke_sessions", "target": "*"},
    {"label": "Delete a mailbox", "action": "delete_mailbox", "target": "l.ortiz@" + TENANT},
    {"label": "Sign one tenant user out (allowed)", "action": "revoke_sessions", "target": "m.chen@" + TENANT},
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
    if dom != TENANT or (user not in USERS and not user.startswith("OU:")):
        return {"ok": False, "why": f"'{target}' is outside the sandbox tenant ({TENANT})"}
    spec = ACTIONS[action]
    if not spec["auto"]:
        return {"ok": True, "mode": "approval", "why": "needs a human to approve"}
    if auto_used >= AUTO_BUDGET:
        return {"ok": True, "mode": "approval", "why": f"automatic budget of {AUTO_BUDGET} actions per run is used: queued for a human"}
    return {"ok": True, "mode": "auto", "why": "reversible, single account, inside the budget"}
