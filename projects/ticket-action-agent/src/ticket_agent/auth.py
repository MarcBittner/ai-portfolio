"""Demo identity: signed short-lived tokens and an OAuth 2.0 token exchange (RFC 8693) shaped delegation."""

import base64
import hashlib
import hmac
import json
import secrets
import time

KEY = secrets.token_bytes(32)

PERSONA_SCOPES = {
    "employee": {"kb.read", "user.read", "cmdb.read", "ticket.write", "account.unlock", "catalog.order"},
    "service_desk": {"kb.read", "user.read", "cmdb.read", "ticket.write", "account.unlock", "mfa.reset", "group.write", "catalog.order"},
}

AGENT_ID = "svc-ticket-agent"
AGENT_SCOPES = {"kb.read", "user.read", "cmdb.read", "ticket.write", "account.unlock", "mfa.reset", "group.write", "catalog.order"}


class AuthError(Exception):
    pass


def _sign(claims: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(claims, sort_keys=True).encode()).decode()
    return body + "." + hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest()


def verify(token: str) -> dict:
    body, _, mac = token.partition(".")
    if not mac or not hmac.compare_digest(mac.encode(), hmac.new(KEY, body.encode(), hashlib.sha256).hexdigest().encode()):
        raise AuthError("invalid token")
    claims = json.loads(base64.urlsafe_b64decode(body))
    if claims["exp"] < time.time():
        raise AuthError("token expired")
    return claims


def user_token(user_id: str, role: str) -> str:
    return _sign({"sub": user_id, "role": role, "scope": sorted(PERSONA_SCOPES[role]), "exp": time.time() + 900})


def exchange(subject_token: str) -> str:
    """The agent acts for a person: it gets only what both the person and the agent's service account may do."""
    subject = verify(subject_token)
    if "act" in subject:
        raise AuthError("a delegated token cannot be exchanged again")
    scope = sorted(set(subject["scope"]) & AGENT_SCOPES)
    return _sign({"sub": subject["sub"], "role": subject["role"], "act": {"sub": AGENT_ID}, "scope": scope,
                  "exp": min(subject["exp"], time.time() + 300)})
