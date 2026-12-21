"""Two ways in: a service API key (pipelines) and a signed bearer token (people, with a role)."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import Header, HTTPException

SECRET = os.environ.get("TOKEN_SECRET", secrets.token_hex(16)).encode()
API_KEY = "demo-ingest-key"
ROLES = ("finance", "engineer")
TTL = 3600


def issue(role: str, user: str) -> str:
    if role not in ROLES:
        raise ValueError("unknown role")
    body = base64.urlsafe_b64encode(json.dumps({"role": role, "user": user, "exp": int(time.time()) + TTL}).encode()).decode()
    sig = hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
    return f"{body}.{sig}"


def verify(token: str) -> dict:
    try:
        body, sig = token.rsplit(".", 1)
        good = hmac.new(SECRET, body.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, good):
            raise ValueError
        claims = json.loads(base64.urlsafe_b64decode(body))
    except Exception as exc:
        raise HTTPException(401, "invalid token") from exc
    if claims["exp"] < time.time():
        raise HTTPException(401, "token expired")
    return claims


def person(authorization: str = Header(default="")) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "bearer token required")
    return verify(authorization[7:])


def finance(authorization: str = Header(default="")) -> dict:
    c = person(authorization)
    if c["role"] != "finance":
        raise HTTPException(403, "finance role required")
    return c


def service(x_api_key: str = Header(default="")) -> str:
    if not hmac.compare_digest(x_api_key, API_KEY):
        raise HTTPException(401, "valid X-API-Key required")
    return "ingest-pipeline"
