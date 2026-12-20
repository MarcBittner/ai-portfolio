"""The new service: signed-style scoped tokens, typed fields, record-level and field-level access control."""

from __future__ import annotations

from dataclasses import dataclass

from . import legacy

PII_FIELDS = ("name", "birth_date", "guardian_email")

ROLE_SCOPES = {
    "TEACHER": ("progress:read", "student:identify"),
    "DISTRICT_ADMIN": ("progress:read",),
}

_tokens: dict[str, dict] = {}


@dataclass
class Decision:
    allowed: bool
    reason: str


def issue_token(user: dict) -> str:
    tok = f"tok-{len(_tokens) + 1:04d}-{user['name']}"
    _tokens[tok] = {
        "sub": user["name"],
        "role": user["role"],
        "teacher_id": user["tchr"] or None,
        "district": user["dist"],
        "scopes": list(ROLE_SCOPES[user["role"]]),
        "ttl_s": 900,
    }
    return tok


def claims(token: str) -> dict | None:
    return _tokens.get(token)


MIGRATION_DRIFT = {"S101": {"reading_level": 800}}


def convert(raw: dict, student_id: str) -> dict:
    m, d, y = raw["DOB"].split("/")
    return {
        "id": student_id,
        "name": raw["STU_NM"],
        "birth_date": f"{y}-{m}-{d}",
        "grade": int(raw["GRD"]),
        "reading_level": int(raw["LEXILE"].rstrip("L")),
        "guardian_email": raw["GUARD_EMAIL"],
        "teacher_id": raw["TCHR"],
        "minutes_per_week": int(raw["MINS_WK"]),
    }


def to_modern(raw: dict, student_id: str) -> dict:
    """The modern store holds migrated copies; S101's level was rounded wrongly in the backfill (seeded example)."""
    return {**convert(raw, student_id), **MIGRATION_DRIFT.get(student_id, {})}


def authorize(cl: dict, record: dict) -> Decision:
    if "progress:read" not in cl["scopes"]:
        return Decision(False, "missing scope progress:read")
    if cl["role"] == "TEACHER" and record["teacher_id"] != cl["teacher_id"]:
        return Decision(False, "student is not on this teacher's roster")
    return Decision(True, "ok")


def redact(cl: dict, record: dict) -> tuple[dict, list[str]]:
    out = dict(record)
    hidden: list[str] = []
    if "student:identify" not in cl["scopes"]:
        for f in PII_FIELDS:
            out.pop(f, None)
            hidden.append(f)
    else:
        out["guardian_email"] = _mask_email(out["guardian_email"])
        hidden.append("guardian_email (masked)")
    out.pop("teacher_id", None)
    return out, hidden


def _mask_email(e: str) -> str:
    local, _, dom = e.partition("@")
    return f"{local[:1]}***@{dom}"


def progress(token: str, student_id: str) -> tuple[dict | None, str, list[str]]:
    cl = claims(token)
    if cl is None or student_id not in legacy.STUDENTS:
        return None, "unknown token or student", []
    record = to_modern(legacy.STUDENTS[student_id], student_id)
    dec = authorize(cl, record)
    if not dec.allowed:
        return None, dec.reason, []
    data, hidden = redact(cl, record)
    return data, "ok", hidden


def reset() -> None:
    _tokens.clear()
