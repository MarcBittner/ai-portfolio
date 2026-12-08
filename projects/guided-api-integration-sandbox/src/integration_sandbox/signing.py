from __future__ import annotations

import hashlib
import hmac

TOLERANCE_S = 300


def sign(secret: str, ts: int, body: str) -> str:
    mac = hmac.new(secret.encode(), f"{ts}.{body}".encode(), hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def verify(secret: str, header: str, body: str, now: int) -> tuple[bool, str]:
    try:
        parts = dict(p.split("=", 1) for p in header.split(","))
        ts, got = int(parts["t"]), parts["v1"]
    except (KeyError, ValueError):
        return False, "malformed signature header"
    if abs(now - ts) > TOLERANCE_S:
        return False, "timestamp outside tolerance"
    want = sign(secret, ts, body).split("v1=")[1]
    return (True, "ok") if hmac.compare_digest(want, got) else (False, "signature mismatch")
