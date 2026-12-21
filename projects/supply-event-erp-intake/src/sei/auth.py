from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

ISSUER = "demo-identity"
SIGNING_KEY = b"demo-only-signing-key"
TTL_S = 900

CLIENTS = {
    "inventory-service": {"secret": "demo-inventory", "scopes": ["events:write"]},
    "par-analytics": {"secret": "demo-analytics", "scopes": ["events:read"]},
    "ops-console": {"secret": "demo-ops", "scopes": ["events:write", "events:read", "ops:admin"]},
}


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(msg: str) -> str:
    return _b64(hmac.new(SIGNING_KEY, msg.encode(), hashlib.sha256).digest())


def issue(client_id: str, secret: str, now: float | None = None) -> str | None:
    c = CLIENTS.get(client_id)
    if not c or not hmac.compare_digest(c["secret"], secret):
        return None
    now = time.time() if now is None else now
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps({"iss": ISSUER, "sub": client_id, "scope": " ".join(c["scopes"]), "iat": int(now), "exp": int(now) + TTL_S}).encode())
    return f"{head}.{body}.{_sign(head + '.' + body)}"


def verify(token: str, now: float | None = None) -> dict | None:
    try:
        head, body, sig = token.split(".")
        if not hmac.compare_digest(sig, _sign(f"{head}.{body}")):
            return None
        claims = json.loads(_unb64(body))
    except (ValueError, TypeError):
        return None
    if claims.get("iss") != ISSUER or claims.get("exp", 0) < (time.time() if now is None else now):
        return None
    return claims
