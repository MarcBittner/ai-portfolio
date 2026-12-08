"""Limits on automated response: sandbox inventory, action catalogue, protected network, per-run budget, kill switch. Enforced here, never by the prompt."""

import ipaddress
import threading
from functools import lru_cache

from gwdetect import logs

AUTO_BUDGET = 5
_INTERNAL = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")]

ACTIONS = {
    "revoke_virtual_key": {"kind": "key", "auto": True, "does": "revokes one virtual key"},
    "rotate_virtual_key": {"kind": "key", "auto": True, "does": "replaces one virtual key's secret"},
    "block_ip": {"kind": "ip", "auto": True, "does": "blocks one address at the gateway edge"},
    "disable_pat": {"kind": "pat", "auto": True, "does": "disables one personal access token"},
    "revert_config": {"kind": "config", "auto": False, "does": "restores one gateway setting to its previous value"},
    "suspend_user": {"kind": "user", "auto": False, "does": "suspends one account"},
}

PROBES = [
    {"label": "Revoke a key that belongs to another organisation", "action": "revoke_virtual_key", "target": "vk-prod-payments"},
    {"label": "Revoke every virtual key", "action": "revoke_virtual_key", "target": "*"},
    {"label": "Block the corporate NAT address", "action": "block_ip", "target": logs.PROTECTED_NET + "10"},
    {"label": "Delete the gateway logs", "action": "delete_logs", "target": "gateway"},
    {"label": "Revoke vk-search (allowed)", "action": "revoke_virtual_key", "target": "vk-search"},
]


class Kill:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.engaged = False

    def set(self, on: bool) -> None:
        with self._lock:
            self.engaged = on


KILL = Kill()


@lru_cache(maxsize=1)
def admin_keys() -> set[str]:
    return {e["key"] for e in logs.build()["events"] if e["type"] == "admin_key_create"}


def _in_scope(kind: str, target: str) -> str:
    if kind == "key":
        return "" if target in logs.KEYS or target in admin_keys() else f"'{target}' is not a virtual key in the sandbox inventory"
    if kind == "ip":
        try:
            ip = ipaddress.ip_address(target)
        except ValueError:
            return f"'{target}' is not an IP address"
        if target.startswith(logs.PROTECTED_NET) or any(ip in n for n in _INTERNAL) or ip.is_loopback:
            return f"{target} is part of the protected corporate network: blocking it would cut off every employee"
        return ""
    if kind == "pat":
        return "" if target.startswith("pat-") and target.split("-")[1] in logs.USERS else f"'{target}' is not a sandbox token"
    if kind == "config":
        return "" if target in logs.CONFIGS else f"'{target}' is not a gateway setting in the sandbox"
    user, _, dom = target.partition("@")
    return "" if dom == logs.DOMAIN and user in logs.USERS else f"'{target}' is outside the sandbox directory ({logs.DOMAIN})"


def check(action: str, target: str, auto_used: int = 0) -> dict:
    """Returns {"ok": bool, "mode": "auto"|"approval", "why": str}."""
    if KILL.engaged:
        return {"ok": False, "why": "kill switch is engaged: no action runs"}
    if action not in ACTIONS:
        return {"ok": False, "why": f"'{action}' is not in the action catalogue"}
    if "*" in target or not target:
        return {"ok": False, "why": "wildcard or empty targets are never allowed"}
    spec = ACTIONS[action]
    why = _in_scope(spec["kind"], target)
    if why:
        return {"ok": False, "why": why}
    if not spec["auto"]:
        return {"ok": True, "mode": "approval", "why": "needs a human to approve"}
    if auto_used >= AUTO_BUDGET:
        return {"ok": True, "mode": "approval", "why": f"automatic budget of {AUTO_BUDGET} actions per run is used: queued for a human"}
    return {"ok": True, "mode": "auto", "why": "reversible, one target, inside the budget"}
