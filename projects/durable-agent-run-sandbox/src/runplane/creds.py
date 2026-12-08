"""Short-lived, per-run credentials. The broker checks them; sandboxed code never sees one."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time

KEY = os.environ.get("RUNPLANE_SIGNING_KEY", "").encode() or secrets.token_bytes(32)
SCOPES = {
    "sre-investigator": ["telemetry:read", "repo:read", "sandbox:exec", "issues:write"],
    "issue-fixer": ["repo:read", "sandbox:exec", "pulls:write"],
    "findings": ["repo:read", "sandbox:exec", "issues:write"],
}


class Denied(Exception):
    pass


def _sign(body: bytes) -> str:
    return hmac.new(KEY, body, hashlib.sha256).hexdigest()


def mint(run_id: str, tenant: str, scopes: list[str], ttl: int = 600) -> str:
    claims = {"run": run_id, "tenant": tenant, "scopes": scopes, "exp": int(time.time()) + ttl}
    body = base64.urlsafe_b64encode(json.dumps(claims).encode())
    return f"{body.decode()}.{_sign(body)}"


def check(token: str, scope: str, tenant: str) -> dict:
    body, _, signature = token.partition(".")
    if not hmac.compare_digest(signature, _sign(body.encode())):
        raise Denied("bad signature")
    claims = json.loads(base64.urlsafe_b64decode(body))
    if claims["exp"] <= time.time():
        raise Denied("token expired")
    if claims["tenant"] != tenant:
        raise Denied(f"token is for tenant {claims['tenant']}, not {tenant}")
    if scope not in claims["scopes"]:
        raise Denied(f"token has no {scope} scope")
    return claims
