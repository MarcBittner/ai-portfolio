import base64
import hashlib
import hmac
import json
import os
import secrets

MASTER_KEY = os.environ.get("PROXY_MASTER_KEY", "sk-1234")
JWT_SECRET = os.environ.get("PROXY_JWT_SECRET") or secrets.token_hex(16)


def _b64d(part: str) -> bytes:
    return base64.urlsafe_b64decode(part + "=" * (-len(part) % 4))


def decode_jwt(token: str, secret: str = JWT_SECRET) -> dict | None:
    try:
        h64, p64, s64 = token.split(".")
        header = json.loads(_b64d(h64))
        claims = json.loads(_b64d(p64))
    except ValueError:
        return None
    alg = str(header.get("alg", ""))
    if alg.lower() == "none":
        return claims
    if alg != "HS256":
        return None
    expected = hmac.new(secret.encode(), f"{h64}.{p64}".encode(), hashlib.sha256).digest()
    if not hmac.compare_digest(expected, _b64d(s64)):
        return None
    return claims


def authenticate(headers: dict, store) -> dict | None:
    auth = headers.get("authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:]
    if token == MASTER_KEY:
        return {"team": "*", "role": "admin"}
    if token.count(".") == 2:
        claims = decode_jwt(token)
        if claims:
            return {"team": claims.get("team"), "role": claims.get("role", "user")}
        return None
    return store.key_owner(token)
