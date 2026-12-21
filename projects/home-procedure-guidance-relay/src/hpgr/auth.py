"""Signed, expiring device tokens (HMAC-SHA256). Stateless, so any replica can verify them."""
import base64
import hashlib
import hmac
import json
import os
import time

ROLES = {"clinician", "headset", "mobile"}
SECRET = os.environ.get("RELAY_SECRET", "demo-only-secret-change-me").encode()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sig(body: str, secret: bytes) -> str:
    return _b64(hmac.new(secret, body.encode(), hashlib.sha256).digest())


def issue(session: str, role: str, device: str, ttl: int = 900, now: float | None = None, secret: bytes = SECRET) -> str:
    if role not in ROLES:
        raise ValueError(f"unknown role {role}")
    exp = int((now if now is not None else time.time()) + ttl)
    body = _b64(json.dumps({"s": session, "r": role, "d": device, "e": exp}, separators=(",", ":")).encode())
    return f"{body}.{_sig(body, secret)}"


def verify(token: str, session: str, now: float | None = None, secret: bytes = SECRET) -> dict:
    """Returns {"role","device"} or raises PermissionError with a reason that is safe to show."""
    try:
        body, sig = token.split(".", 1)
        claims = json.loads(_unb64(body))
    except Exception as e:
        raise PermissionError("malformed token") from e
    if not hmac.compare_digest(sig, _sig(body, secret)):
        raise PermissionError("bad signature")
    if claims.get("s") != session:
        raise PermissionError("token is for another session")
    if claims.get("e", 0) < (now if now is not None else time.time()):
        raise PermissionError("token expired")
    return {"role": claims["r"], "device": claims["d"]}
