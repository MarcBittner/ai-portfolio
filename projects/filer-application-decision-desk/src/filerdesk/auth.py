import secrets
import time

import jwt

SCOPES = {
    "filer": "applications:read applications:submit",
    "examiner-a": "applications:read applications:decide",
    "examiner-b": "applications:read applications:decide",
    "support": "applications:read runs:redrive audit:verify",
}
ISSUER, AUDIENCE, LIFE = "filer-desk-demo", "filer-desk", 3600


class Tokens:
    def __init__(self):
        self.secret = secrets.token_bytes(32)

    def issue(self, role: str, room: str, life: int = LIFE) -> str:
        claims = {"iss": ISSUER, "aud": AUDIENCE, "sub": role, "room": room, "scope": SCOPES[role], "exp": time.time() + life}
        return jwt.encode(claims, self.secret, "HS256")

    def read(self, token: str) -> dict:
        need = ["iss", "aud", "sub", "room", "scope", "exp"]
        return jwt.decode(token, self.secret, ["HS256"], audience=AUDIENCE, issuer=ISSUER, options={"require": need})
