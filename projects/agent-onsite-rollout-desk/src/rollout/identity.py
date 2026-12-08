"""A stand-in customer identity provider: signed tokens, key rotation, group-to-scope mapping."""

import base64
import hashlib
import hmac
import json

AUDIENCE = "agent-runtime"
NOW = 1_800_000_000  # fixed clock so runs and model prompts are reproducible

GROUP_SCOPES = {
    "support-agents": {"crm:read", "warehouse:read", "tickets:write"},
    "support-readonly": {"crm:read"},
}


class AuthError(Exception):
    pass


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).decode().rstrip("=")


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def _secret(kid: str) -> bytes:
    # Demo keys only: nothing real is signed with these.
    return hashlib.sha256(f"demo-signing-key:{kid}".encode()).digest()


def mint(kid: str, claims: dict) -> str:
    head = _b64(json.dumps({"alg": "HS256", "kid": kid}).encode())
    body = _b64(json.dumps(claims).encode())
    sig = hmac.new(_secret(kid), f"{head}.{body}".encode(), hashlib.sha256).digest()
    return f"{head}.{body}.{_b64(sig)}"


def verify(token: str, trusted_kids: list[str], groups_claim: str) -> set[str]:
    head, body, sig = token.split(".")
    kid = json.loads(_unb64(head))["kid"]
    if kid not in trusted_kids:
        raise AuthError(f"unknown signing key '{kid}' (cached keys: {', '.join(trusted_kids)})")
    expect = hmac.new(_secret(kid), f"{head}.{body}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(expect, _unb64(sig)):
        raise AuthError("bad signature")
    claims = json.loads(_unb64(body))
    if claims.get("aud") != AUDIENCE:
        raise AuthError(f"wrong audience '{claims.get('aud')}'")
    if claims.get("exp", 0) <= NOW:
        raise AuthError("token expired")
    scopes: set[str] = set()
    for group in claims.get(groups_claim, []):
        scopes |= GROUP_SCOPES.get(group, set())
    if not scopes:
        present = ", ".join(sorted(claims))
        raise AuthError(f"no scopes: claim '{groups_claim}' empty or missing (claims: {present})")
    return scopes
