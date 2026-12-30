"""HS256 tokens for the two demo roles."""

import base64
import hashlib
import hmac
import json
import secrets
import time

KEY = secrets.token_bytes(32)
ROLES = {"coordinator": "Intake coordinator", "nurse": "Nurse reviewer"}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sign(body: str) -> str:
    return _b64(hmac.new(KEY, body.encode(), hashlib.sha256).digest())


def issue(sid: str, role: str, ttl: int = 3600) -> str:
    body = _b64(b'{"alg":"HS256","typ":"JWT"}') + "." + _b64(
        json.dumps({"sid": sid, "role": role, "exp": int(time.time()) + ttl}).encode())
    return body + "." + _sign(body)


def verify(token: str) -> dict | None:
    try:
        head, payload, sig = token.split(".")
        if not hmac.compare_digest(sig.encode(), _sign(head + "." + payload).encode()):
            return None
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        return None
    return claims if claims["exp"] > time.time() else None
