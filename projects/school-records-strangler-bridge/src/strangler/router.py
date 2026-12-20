"""Strangler facade: per-route mode, shadow comparison, audit trail, rollback."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from . import legacy, modern

MODES = ("legacy", "shadow", "modern")
ROUTES = ("student.progress",)


@dataclass
class State:
    modes: dict[str, str] = field(default_factory=lambda: dict.fromkeys(ROUTES, "legacy"))
    audit: list[dict] = field(default_factory=list)
    shadow_runs: int = 0
    shadow_mismatches: int = 0


STATE = State()


def reset() -> None:
    global STATE
    STATE = State()
    legacy.reset()
    modern.reset()


def set_mode(route: str, mode: str) -> str | None:
    if route not in ROUTES or mode not in MODES:
        return None
    STATE.modes[route] = mode
    return mode


def normalize_legacy(raw: dict) -> dict:
    """Legacy shape mapped to the modern field names so the two can be compared."""
    m = modern.convert(raw, "")
    m.pop("id")
    return m


def diff(old: dict, new: dict) -> list[dict]:
    keys = sorted(set(old) | set(new))
    return [{"field": k, "legacy": old.get(k), "modern": new.get(k)} for k in keys if old.get(k) != new.get(k)]


def _log(route: str, who: str, student: str, served_by: str, outcome: str, fields: list[str]) -> None:
    STATE.audit.append(
        {"n": len(STATE.audit) + 1, "t": round(time.time()), "route": route, "who": who, "student": student, "served_by": served_by, "outcome": outcome, "fields": fields}
    )


def handle_progress(session: str, student_id: str) -> tuple[int, dict]:
    route = "student.progress"
    mode = STATE.modes[route]
    user = legacy.session_user(session)
    if user is None:
        return 401, {"error": "no valid session"}
    if mode == "legacy":
        raw = legacy.progress(session, student_id)
        if raw is None:
            return 404, {"error": "unknown student"}
        _log(route, user["name"], student_id, "legacy", "allowed", sorted(raw))
        return 200, {"served_by": "legacy", "data": raw, "note": "legacy returns every column to every signed-in user"}
    token = modern.issue_token(user)
    data, reason, hidden = modern.progress(token, student_id)
    if mode == "shadow":
        STATE.shadow_runs += 1
        raw = legacy.progress(session, student_id)
        deltas: list[dict] = []
        if raw is not None and data is not None:
            expected = {**normalize_legacy(raw), "id": student_id}
            skip = {"teacher_id", *hidden_names(hidden)}
            deltas = [d for d in diff(expected, data) if d["field"] not in skip]
        policy_gap = raw is not None and data is None
        if deltas or policy_gap:
            STATE.shadow_mismatches += 1
        _log(route, user["name"], student_id, "legacy (shadow: modern)", "allowed" if raw else "unknown", sorted(raw or {}))
        return 200, {
            "served_by": "legacy",
            "data": raw,
            "shadow": {"modern_decision": reason, "field_deltas": deltas, "access_difference": policy_gap, "hidden_in_modern": hidden},
        }
    if data is None:
        _log(route, user["name"], student_id, "modern", f"denied: {reason}", [])
        return 403, {"served_by": "modern", "error": reason}
    _log(route, user["name"], student_id, "modern", "allowed", sorted(data))
    return 200, {"served_by": "modern", "data": data, "hidden": hidden, "claims": modern.claims(token)}


def hidden_names(hidden: list[str]) -> set[str]:
    return {h.split(" ")[0] for h in hidden}
