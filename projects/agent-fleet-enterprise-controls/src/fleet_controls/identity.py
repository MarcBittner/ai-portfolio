"""SSO-style sign-in: a signed IdP assertion, group-to-role mapping, directory (SCIM) status.

The demo IdP signs HS256 assertions with a per-process key. Verification pins
the algorithm, checks signature, expiry, audience and issuer, then maps the
asserted groups to a role. A user deprovisioned in the directory is refused
even with a valid assertion, and a user whose groups map to nothing gets no role.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from dataclasses import dataclass

AUDIENCE = "agent-console"
ISSUER = "https://idp.demo.example"
_KEY = os.environ.get("IDP_DEMO_KEY", "").encode() or secrets.token_bytes(32)

ROLES_BY_PRIVILEGE = ["auditor", "contractor", "developer", "admin"]
GROUP_ROLE = {
    "sec-audit": "auditor",
    "ext-contractors": "contractor",
    "eng-platform": "developer",
    "it-admins": "admin",
}

DIRECTORY = {
    "priya.nair@acme.example": {"name": "Priya Nair", "groups": ["eng-platform", "all-staff"], "active": True},
    "dana.ortiz@contractors.example": {"name": "Dana Ortiz", "groups": ["ext-contractors", "all-staff"], "active": True},
    "sam.okafor@acme.example": {"name": "Sam Okafor", "groups": ["it-admins"], "active": True},
    "lena.fischer@acme.example": {"name": "Lena Fischer", "groups": ["sec-audit"], "active": True},
    "tom.reyes@acme.example": {"name": "Tom Reyes", "groups": ["marketing", "all-staff"], "active": True},
    "jo.kim@acme.example": {"name": "Jo Kim", "groups": ["eng-platform"], "active": False},
}


class AuthError(Exception):
    pass


@dataclass(frozen=True)
class Principal:
    user: str
    name: str
    role: str
    groups: tuple[str, ...]
    mapped: tuple[str, ...]


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(signing_input: str) -> str:
    return _b64(hmac.new(_KEY, signing_input.encode(), hashlib.sha256).digest())


def issue_assertion(user: str, ttl: int = 300, now: float | None = None) -> str:
    if user not in DIRECTORY:
        raise AuthError("unknown user")
    t = int(now if now is not None else time.time())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": user, "groups": DIRECTORY[user]["groups"], "iat": t, "exp": t + ttl}
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps(claims).encode())
    return f"{head}.{body}.{_sign(head + '.' + body)}"


def forge_groups(token: str, groups: list[str]) -> str:
    head, body, sig = token.split(".")
    claims = json.loads(_unb64(body))
    claims["groups"] = groups
    return f"{head}.{_b64(json.dumps(claims).encode())}.{sig}"


def decode_claims(token: str) -> dict:
    try:
        return json.loads(_unb64(token.split(".")[1]))
    except (IndexError, ValueError):
        return {}


def role_for(groups: list[str]) -> tuple[str | None, list[str]]:
    mapped = [g for g in groups if g in GROUP_ROLE]
    if not mapped:
        return None, []
    roles = {GROUP_ROLE[g] for g in mapped}
    return min(roles, key=ROLES_BY_PRIVILEGE.index), mapped


def verify_assertion(token: str, now: float | None = None) -> Principal:
    parts = token.split(".")
    if len(parts) != 3:
        raise AuthError("malformed assertion")
    head, body, sig = parts
    try:
        header = json.loads(_unb64(head))
        claims = json.loads(_unb64(body))
    except ValueError as e:
        raise AuthError("malformed assertion") from e
    if header.get("alg") != "HS256":
        raise AuthError("algorithm not accepted")
    if not hmac.compare_digest(sig, _sign(f"{head}.{body}")):
        raise AuthError("signature invalid")
    if claims.get("iss") != ISSUER or claims.get("aud") != AUDIENCE:
        raise AuthError("wrong issuer or audience")
    if (now if now is not None else time.time()) >= claims.get("exp", 0):
        raise AuthError("assertion expired")
    user = claims.get("sub", "")
    entry = DIRECTORY.get(user)
    if not entry or not entry["active"]:
        raise AuthError("account deprovisioned in the directory")
    groups = list(claims.get("groups", []))
    role, mapped = role_for(groups)
    if role is None:
        raise AuthError("no asserted group maps to a role")
    return Principal(user, entry["name"], role, tuple(groups), tuple(mapped))
