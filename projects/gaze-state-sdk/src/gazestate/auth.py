import secrets
import time

import jwt

ISSUER = "gaze-state-demo"
AUDIENCE = "gaze-state-api"
# Per process: tokens die with a restart. A real deployment verifies an identity provider's keys.
KEY = secrets.token_bytes(32)

CLIENTS = {
    "research-app": {"scope": "sessions:analyze", "ttl": 300},
    "readonly-dashboard": {"scope": "sessions:read", "ttl": 300},
    "expired-token": {"scope": "sessions:analyze", "ttl": -60},
}


def issue(client):
    spec = CLIENTS[client]
    now = int(time.time())
    claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": client, "scope": spec["scope"], "exp": now + spec["ttl"]}
    return jwt.encode(claims, KEY, algorithm="HS256")


def verify(token):
    return jwt.decode(token, KEY, algorithms=["HS256"], audience=AUDIENCE, issuer=ISSUER,
                      options={"require": ["exp", "sub"]})
