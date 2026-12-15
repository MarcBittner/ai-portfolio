"""Per-visitor state keyed by cookie, so one visitor's adopted targets never show in another's session."""

from __future__ import annotations

import secrets
import time

MAX_SESSIONS = 500
_sessions: dict[str, dict] = {}


def fresh() -> dict:
    return {"adopted": {}, "audit": []}


def new_id() -> str:
    return secrets.token_urlsafe(12)


def get(sid: str | None) -> tuple[str, dict]:
    if not sid or sid not in _sessions:
        sid = new_id()
        _sessions[sid] = fresh()
        if len(_sessions) > MAX_SESSIONS:
            _sessions.pop(next(iter(_sessions)))
    return sid, _sessions[sid]


def peek(sid: str | None) -> dict:
    return _sessions.get(sid or "", fresh())


def reset(sid: str) -> dict:
    _sessions[sid] = fresh()
    return _sessions[sid]


def stamp() -> str:
    return time.strftime("%H:%M:%S", time.gmtime())
