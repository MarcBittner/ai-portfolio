"""Signed bearer tokens. The tenant claim is the only source of the tenant for every query."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

SECRET = os.environ.get("DTP_SECRET", "demo-only-signing-key").encode()


class AuthError(Exception):
    pass


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def issue(tenant: str, scope: str = "read", ttl: int = 3600, now: float | None = None) -> str:
    body = _b64(json.dumps({"tenant": tenant, "scope": scope, "exp": int((now or time.time()) + ttl)}).encode())
    return f"{body}.{_b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())}"


def verify(token: str, tenants: set[str], now: float | None = None) -> dict:
    try:
        body, sig = token.split(".")
        if not hmac.compare_digest(sig, _b64(hmac.new(SECRET, body.encode(), hashlib.sha256).digest())):
            raise AuthError("bad signature")
        claims = json.loads(_unb64(body))
    except (ValueError, KeyError) as e:
        raise AuthError("malformed token") from e
    if claims.get("exp", 0) < (now or time.time()):
        raise AuthError("token expired")
    if claims.get("tenant") not in tenants:
        raise AuthError("unknown tenant")
    return claims
