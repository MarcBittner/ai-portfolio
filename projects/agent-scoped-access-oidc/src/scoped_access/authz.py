import threading
import time
import uuid

from .jwt import Key, TokenError, new_key, peek_header, sign, verify_signature
from .world import (API_AUDIENCE, CLIENTS, HUMAN_ONLY_SCOPES, ISSUER, TOKEN_EXCHANGE, UI_AUDIENCE,
                    USERS, user_scopes)


class OAuthError(Exception):
    def __init__(self, error: str, description: str, status: int = 400):
        super().__init__(error)
        self.error, self.description, self.status = error, description, status


class AuthServer:
    def __init__(self):
        self.lock = threading.Lock()
        self.reset()

    def reset(self):
        self.offset = 0
        self.keys: list[Key] = [new_key("k1")]
        self.revoked: set[str] = set()
        self.issued: dict[str, dict] = {}

    def now(self) -> int:
        return int(time.time()) + self.offset

    @property
    def active(self) -> Key:
        return next(k for k in reversed(self.keys) if not k.retired)

    def rotate(self) -> str:
        with self.lock:
            kid = f"k{len(self.keys) + 1}"
            self.keys.append(new_key(kid))
            for k in self.keys[:-1]:
                k.retired = True
            return kid

    def jwks(self) -> dict:
        return {"keys": [k.jwk() for k in self.keys[-2:]]}

    def _mint(self, claims: dict) -> tuple[str, dict]:
        now = self.now()
        full = {"iss": ISSUER, "iat": now, "jti": uuid.uuid4().hex[:12], **claims}
        token = sign(self.active, full)
        self.issued[full["jti"]] = full
        return token, full

    def login(self, user: str) -> dict:
        if user not in USERS:
            raise OAuthError("invalid_request", f"unknown user {user}")
        token, claims = self._mint({
            "sub": user, "aud": UI_AUDIENCE, "exp": self.now() + 1800,
            "groups": USERS[user]["groups"], "typ": "id_token"})
        return {"id_token": token, "claims": claims}

    def _client(self, client_id: str, secret: str) -> dict:
        client = CLIENTS.get(client_id)
        if not client or client["secret"] != secret:
            raise OAuthError("invalid_client", "unknown client or wrong secret", 401)
        return client

    def _subject(self, token: str) -> dict:
        try:
            kid = peek_header(token).get("kid")
            jwk = next((k for k in self.jwks()["keys"] if k["kid"] == kid), None)
            if jwk is None:
                raise TokenError("unknown-kid")
            claims = verify_signature(token, jwk)
        except TokenError as exc:
            raise OAuthError("invalid_grant", f"subject_token rejected: {exc.reason}") from exc
        if claims.get("aud") != UI_AUDIENCE or claims.get("exp", 0) <= self.now():
            raise OAuthError("invalid_grant", "subject_token expired or for another audience")
        if claims["jti"] in self.revoked:
            raise OAuthError("invalid_grant", "subject_token revoked")
        return claims

    def token(self, form: dict) -> dict:
        grant = form.get("grant_type", "")
        client_id = form.get("client_id", "")
        client = self._client(client_id, form.get("client_secret", ""))
        wanted = [s for s in form.get("scope", "").split() if s]
        if not wanted:
            raise OAuthError("invalid_scope", "scope is required")
        outside = [s for s in wanted if s not in client["scopes"]]
        if outside:
            raise OAuthError("invalid_scope", f"client may not request: {' '.join(outside)}")
        claims = {"aud": API_AUDIENCE, "client_id": client_id, "typ": "access_token",
                  "services": client["services"], "regions": client["regions"]}
        if grant == "client_credentials":
            human = [s for s in wanted if s in HUMAN_ONLY_SCOPES]
            if human:
                raise OAuthError("invalid_scope",
                                 f"{' '.join(human)} needs a human: use token exchange", 403)
            claims |= {"sub": client_id, "scope": " ".join(wanted),
                       "exp": self.now() + client["ttl"]}
        elif grant == TOKEN_EXCHANGE:
            person = self._subject(form.get("subject_token", ""))
            held = user_scopes(person["sub"])
            lacking = [s for s in wanted if s not in held]
            if lacking:
                raise OAuthError("invalid_scope",
                                 f"{person['sub']} does not hold: {' '.join(lacking)}", 403)
            claims |= {"sub": person["sub"], "act": {"sub": client_id}, "scope": " ".join(wanted),
                       "exp": self.now() + min(client["ttl"], 300)}
        else:
            raise OAuthError("unsupported_grant_type", grant or "missing grant_type")
        token, full = self._mint(claims)
        return {"access_token": token, "token_type": "Bearer",
                "expires_in": full["exp"] - full["iat"], "scope": full["scope"], "claims": full}

    def revoke(self, jti: str):
        if jti in self.issued:
            self.revoked.add(jti)
