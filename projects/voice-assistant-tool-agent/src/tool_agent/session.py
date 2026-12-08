"""Voice-session access tokens: HS256 JWTs that carry both the realtime-room grant and the
tool scopes the agent may use for that session. Stdlib only.

The media leg (a WebRTC room plus a speech model) is out of scope here; this is the
credential layer that would sit in front of it. Scopes are fixed per template, so a
client cannot ask for more than the template allows.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

TTL = 900
_KEY = os.environ.get("SESSION_SIGNING_KEY") or secrets.token_hex(32)

READ = ["calendar:read", "flights:read", "memory:read", "docs:read"]
TEMPLATES: dict[str, list[str]] = {
    "assistant": READ + ["calendar:write", "memory:write"],
    "booking": READ + ["calendar:write", "memory:write", "flights:book"],
    "inbox": READ + ["email:send"],
    "readonly": READ,
}
ROOM_GRANT = {"roomJoin": True, "canSubscribe": True, "canPublish": True,
              "canPublishData": False}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


def _sign(data: str, key: str) -> str:
    return _b64(hmac.new(key.encode(), data.encode(), hashlib.sha256).digest())


def mint(user: str, ws: str, template: str, *, ttl: int = TTL, now: float | None = None,
         key: str | None = None) -> str:
    if template not in TEMPLATES:
        raise ValueError(f"unknown template; valid: {sorted(TEMPLATES)}")
    t = int(time.time() if now is None else now)
    claims = {"iss": "tool-agent", "sub": user, "ws": ws, "tpl": template,
              "scopes": TEMPLATES[template], "iat": t, "exp": t + ttl,
              "jti": secrets.token_hex(6),
              "video": {"room": f"{ws}-{user}", **ROOM_GRANT}}
    head = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
    body = _b64(json.dumps(claims, separators=(",", ":")).encode())
    return f"{head}.{body}.{_sign(f'{head}.{body}', key or _KEY)}"


def verify(token: str, *, now: float | None = None, key: str | None = None) -> dict:
    """Return the claims or raise ValueError with the reason."""
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("malformed token")
    if not hmac.compare_digest(_sign(f"{parts[0]}.{parts[1]}", key or _KEY), parts[2]):
        raise ValueError("bad signature")
    try:
        header = json.loads(base64.urlsafe_b64decode(parts[0] + "=" * (-len(parts[0]) % 4)))
        claims = json.loads(base64.urlsafe_b64decode(parts[1] + "=" * (-len(parts[1]) % 4)))
    except ValueError as exc:
        raise ValueError("malformed token") from exc
    if header.get("alg") != "HS256":
        raise ValueError("unsupported algorithm")
    if (time.time() if now is None else now) >= claims.get("exp", 0):
        raise ValueError("token expired")
    allowed = TEMPLATES.get(claims.get("tpl", ""))
    if allowed is None or not set(claims.get("scopes", [])) <= set(allowed):
        raise ValueError("scopes exceed the template")
    return claims
