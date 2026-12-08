"""A stand-in identity provider: signed, short-lived tokens carrying directory groups (HS256)."""
import base64
import hashlib
import hmac
import json
import secrets
import time

from . import data

KEY = secrets.token_bytes(32)
ISSUER = "https://idp.example.internal"
AUDIENCE = "rag-connector"


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _sign(body: str) -> str:
    return _b64(hmac.new(KEY, body.encode(), hashlib.sha256).digest())


def mint(user: str, ttl: int = 300, now: float | None = None) -> str:
    now = time.time() if now is None else now
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": user, "groups": data.USERS[user]["groups"],
              "exp": int(now) + ttl, "jti": secrets.token_hex(6)}
    body = _b64(b'{"alg":"HS256","typ":"JWT"}') + "." + _b64(json.dumps(claims).encode())
    return body + "." + _sign(body)


def forge(token: str, group: str) -> str:
    """Edit the claims and keep the old signature, as an attacker would."""
    head, payload, sig = token.split(".")
    claims = json.loads(_unb64(payload))
    claims["groups"] = claims["groups"] + [group]
    return f"{head}.{_b64(json.dumps(claims).encode())}.{sig}"


def verify(token: str, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    try:
        head, payload, sig = token.split(".")
        if json.loads(_unb64(head)).get("alg") != "HS256":
            raise PermissionError("unexpected signing algorithm")
        if not hmac.compare_digest(sig.encode(), _sign(f"{head}.{payload}").encode()):
            raise PermissionError("signature does not match")
        claims = json.loads(_unb64(payload))
    except (ValueError, AttributeError) as e:
        raise PermissionError("malformed token") from e
    if claims.get("iss") != ISSUER or claims.get("aud") != AUDIENCE:
        raise PermissionError("wrong issuer or audience")
    if claims.get("exp", 0) <= now:
        raise PermissionError("token expired")
    return claims
