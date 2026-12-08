from __future__ import annotations

import hashlib
import hmac
import os
import re

SECRET = os.environ.get("TUTOR_SECRET", "").encode() or os.urandom(32)
NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_-]{1,23}$")
ROLES = ("student", "teacher")

PERMISSIONS = {
    "student": {"check", "me", "problems"},
    "teacher": {"problems", "class", "events", "rebuild"},
}


def _sig(role: str, name: str) -> str:
    return hmac.new(SECRET, f"{role}.{name}".encode(), hashlib.sha256).hexdigest()[:24]


def issue(name: str, role: str) -> str:
    if role not in ROLES or not NAME.match(name):
        raise ValueError("bad name or role")
    return f"{role}.{name}.{_sig(role, name)}"


def verify(token: str | None) -> tuple[str, str] | None:
    if not token:
        return None
    parts = token.split(".")
    if len(parts) != 3 or parts[0] not in ROLES or not NAME.match(parts[1]):
        return None
    if not hmac.compare_digest(parts[2], _sig(parts[0], parts[1])):
        return None
    return parts[1], parts[0]


def allowed(role: str, action: str) -> bool:
    return action in PERMISSIONS.get(role, set())
