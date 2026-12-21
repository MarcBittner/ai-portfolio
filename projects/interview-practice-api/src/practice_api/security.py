from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from . import db

_EMAIL_RX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_TOKEN_RX = re.compile(r"demo-[a-z]+-[a-z]+-token")


@dataclass(frozen=True)
class Identity:
    id: int
    handle: str
    role: str
    email_masked: str


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def authenticate(db_path: str, token: str) -> Identity | None:
    digest = token_hash(token)
    conn = db.connect(db_path)
    try:
        row = conn.execute("SELECT id, handle, role, email FROM learners WHERE token_hash = ?", (digest,)).fetchone()
    finally:
        conn.close()
    if row is None:
        return None
    return Identity(id=int(row["id"]), handle=str(row["handle"]), role=str(row["role"]), email_masked=mask_email(str(row["email"])))


def mask_email(email: str) -> str:
    local, sep, domain = email.partition("@")
    if not sep:
        return "***"
    return f"{local[:1]}***@{domain}" if local else f"***@{domain}"


def redact(text: str) -> str:
    masked = _EMAIL_RX.sub(lambda m: mask_email(m.group(0)), text)
    return _TOKEN_RX.sub("[redacted-token]", masked)
