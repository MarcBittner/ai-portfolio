"""The old application: opaque session ids, flat upper-case-ish columns, string-typed values."""

from __future__ import annotations

STUDENTS = {
    "S100": {"STU_NM": "Maya Okafor", "DOB": "03/14/2014", "GRD": "4", "LEXILE": "620L", "GUARD_EMAIL": "t.okafor@example.org", "TCHR": "T7", "MINS_WK": "95"},
    "S101": {"STU_NM": "Liam Chen", "DOB": "11/02/2013", "GRD": "5", "LEXILE": "810L", "GUARD_EMAIL": "j.chen@example.org", "TCHR": "T7", "MINS_WK": "120"},
    "S200": {"STU_NM": "Ana Duarte", "DOB": "07/21/2015", "GRD": "3", "LEXILE": "480L", "GUARD_EMAIL": "r.duarte@example.org", "TCHR": "T9", "MINS_WK": "60"},
}

USERS = {
    "ms.rivera": {"role": "TEACHER", "tchr": "T7", "dist": "D1"},
    "mr.gold": {"role": "TEACHER", "tchr": "T9", "dist": "D1"},
    "dir.patel": {"role": "DISTRICT_ADMIN", "tchr": "", "dist": "D1"},
}

_sessions: dict[str, str] = {}


def login(user: str) -> str | None:
    if user not in USERS:
        return None
    sid = f"LGCY-{len(_sessions) + 1:04d}-{abs(hash(user)) % 9999:04d}"
    _sessions[sid] = user
    return sid


def session_user(sid: str) -> dict | None:
    name = _sessions.get(sid)
    return {"name": name, **USERS[name]} if name else None


def progress(sid: str, student_id: str) -> dict | None:
    """Legacy trusts the session only; any logged-in user can read any student (the defect the migration fixes)."""
    if sid not in _sessions or student_id not in STUDENTS:
        return None
    return dict(STUDENTS[student_id])


def reset() -> None:
    _sessions.clear()
