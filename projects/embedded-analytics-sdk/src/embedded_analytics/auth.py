"""Signed tenant tokens, as a host app's backend would mint them for its own user. The tenant
comes only from here; the question and the model never choose it."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from embedded_analytics.data import TENANTS

_SECRET = os.environ.get("TOKEN_SECRET", "").encode() or secrets.token_bytes(32)
TTL = 3600


class TokenError(ValueError):
    pass


def _sig(body: bytes) -> str:
    return base64.urlsafe_b64encode(hmac.new(_SECRET, body, hashlib.sha256).digest()).decode()


def mint(tenant_id: str, now: float | None = None) -> str:
    if tenant_id not in TENANTS:
        raise TokenError("unknown tenant")
    body = base64.urlsafe_b64encode(json.dumps(
        {"t": tenant_id, "exp": int((now or time.time()) + TTL)}).encode())
    return f"{body.decode()}.{_sig(body)}"


def verify(token: str, now: float | None = None) -> str:
    try:
        body, sig = token.split(".")
        if not hmac.compare_digest(sig, _sig(body.encode())):
            raise TokenError("bad signature")
        claims = json.loads(base64.urlsafe_b64decode(body))
    except TokenError:
        raise
    except Exception as exc:
        raise TokenError("malformed token") from exc
    if claims.get("exp", 0) < (now or time.time()):
        raise TokenError("token expired")
    if claims.get("t") not in TENANTS:
        raise TokenError("unknown tenant")
    return claims["t"]
