"""Client-credentials flow shaped like a Salesforce Connected App: POST a client id and secret
to the token endpoint, get a short-lived signed bearer token carrying scopes."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

KEY = os.environ.get("TOKEN_KEY", secrets.token_hex(16)).encode()
TTL = 900
CLIENTS = {
    "portal-intake": {"secret": "demo-portal-secret", "scopes": ["case:create", "case:read"]},
    "reporting-bi": {"secret": "demo-reporting-secret", "scopes": ["case:read"]},
}


def _sig(body: str) -> str:
    return hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()


def issue(client_id: str, secret: str, now: float | None = None) -> dict | None:
    c = CLIENTS.get(client_id)
    if not c or not hmac.compare_digest(c["secret"], secret or ""):
        return None
    body = base64.urlsafe_b64encode(json.dumps(
        {"cid": client_id, "scope": c["scopes"], "exp": int((now or time.time()) + TTL)}).encode()).decode()
    return {"access_token": f"{body}.{_sig(body)}", "token_type": "Bearer", "expires_in": TTL,
            "scope": " ".join(c["scopes"])}


def check(header: str | None, need: str, now: float | None = None) -> tuple[int, dict | None, str]:
    if not header or not header.startswith("Bearer "):
        return 401, None, "Missing bearer token"
    try:
        body, sig = header[7:].rsplit(".", 1)
        if not hmac.compare_digest(sig, _sig(body)):
            return 401, None, "Invalid token signature"
        claims = json.loads(base64.urlsafe_b64decode(body))
    except (ValueError, TypeError):
        return 401, None, "Malformed token"
    if claims["exp"] < (now or time.time()):
        return 401, None, "Session expired or invalid"
    if need not in claims["scope"]:
        return 403, claims, f"Token lacks scope {need}"
    return 200, claims, ""
