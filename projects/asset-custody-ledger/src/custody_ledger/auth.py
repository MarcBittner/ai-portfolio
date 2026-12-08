"""Signed session tokens and partner webhook signatures. The secret exists only in this process."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from typing import Any

SECRET = os.urandom(32)


def _mac(key: bytes, msg: bytes) -> str:
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def make_token(ws: str, role: str, account: str | None) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"ws": ws, "role": role, "account": account}).encode()).decode()
    return f"{body}.{_mac(SECRET, body.encode())}"


def read_token(token: str) -> dict[str, Any] | None:
    body, _, sig = token.partition(".")
    if not sig or not hmac.compare_digest(sig, _mac(SECRET, body.encode())):
        return None
    try:
        d = json.loads(base64.urlsafe_b64decode(body.encode()))
    except ValueError:
        return None
    return d if isinstance(d, dict) else None


def partner_secret(ws: str) -> bytes:
    return _mac(SECRET, b"partner:" + ws.encode()).encode()


def sign_body(secret: bytes, body: bytes) -> str:
    return _mac(secret, body)


def signature_ok(ws: str, body: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign_body(partner_secret(ws), body), signature or "")
