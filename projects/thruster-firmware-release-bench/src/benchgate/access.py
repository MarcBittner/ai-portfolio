"""Deny-by-default access rules and a hash-chained audit log."""

import hashlib
import json
import time

USERS = {
    "firmware": {"label": "Firmware engineer", "us_person": True, "can": {"run", "download"}},
    "test": {"label": "Test engineer", "us_person": True, "can": {"run", "approve", "download"}},
    "contractor": {"label": "Overseas contractor", "us_person": False, "can": {"download"}},
}


def check(user: str, action: str, controlled: bool = False) -> str | None:
    """Return why the action is refused, or None when it is allowed."""
    who = USERS.get(user)
    if not who or action not in who["can"]:
        return f"{who['label'] if who else 'Unknown user'} may not {action}."
    if controlled and not who["us_person"]:
        return "Export-controlled firmware: restricted to U.S. persons."
    return None


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


class AuditLog:
    def __init__(self):
        self.entries: list[dict] = []

    def add(self, user: str, action: str, allowed: bool, detail: str) -> None:
        entry = {
            "n": len(self.entries) + 1,
            "time": time.strftime("%H:%M:%S", time.gmtime()),
            "user": USERS.get(user, {}).get("label", user),
            "action": action,
            "allowed": allowed,
            "detail": detail,
            "prev": self.entries[-1]["hash"] if self.entries else "0" * 64,
        }
        entry["hash"] = _digest(entry)
        self.entries.append(entry)

    def intact(self) -> bool:
        prev = "0" * 64
        for entry in self.entries:
            if entry["prev"] != prev or entry["hash"] != _digest(entry):
                return False
            prev = entry["hash"]
        return True
