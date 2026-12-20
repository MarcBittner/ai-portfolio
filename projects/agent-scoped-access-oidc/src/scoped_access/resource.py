import time
from dataclasses import dataclass, field

from .authz import AuthServer
from .jwt import TokenError, peek_header, verify_signature
from .world import API_AUDIENCE, CUSTOMERS, ISSUER, LOGS, VAULT


@dataclass
class Decision:
    allowed: bool
    reason: str
    status: int
    claims: dict = field(default_factory=dict)
    data: object = None


class ResourceServer:
    def __init__(self, auth: AuthServer):
        self.auth = auth
        self.reset()

    def reset(self):
        self.cache: dict[str, dict] = {}
        self.stats = {"verified": 0, "jwks_hits": 0, "jwks_fetches": 0, "verify_us_total": 0}
        self.audit: list[dict] = []

    def _jwk(self, kid: str) -> dict:
        if kid in self.cache:
            self.stats["jwks_hits"] += 1
            return self.cache[kid]
        self.stats["jwks_fetches"] += 1
        for jwk in self.auth.jwks()["keys"]:
            self.cache[jwk["kid"]] = jwk
        if kid not in self.cache:
            raise TokenError("unknown-kid")
        return self.cache[kid]

    def authenticate(self, token: str | None) -> tuple[dict | None, str]:
        if not token:
            return None, "no-token"
        started = time.perf_counter()
        try:
            claims = verify_signature(token, self._jwk(peek_header(token).get("kid", "")))
        except TokenError as exc:
            return None, exc.reason
        finally:
            self.stats["verify_us_total"] += int((time.perf_counter() - started) * 1e6)
        self.stats["verified"] += 1
        if claims.get("iss") != ISSUER or claims.get("aud") != API_AUDIENCE:
            return None, "wrong-audience"
        if claims.get("exp", 0) <= self.auth.now():
            return None, "expired"
        if claims.get("jti") in self.auth.revoked:
            return None, "revoked"
        return claims, "ok"

    def handle(self, method: str, path: str, token: str | None) -> Decision:
        claims, reason = self.authenticate(token)
        if claims is None:
            return self._log(Decision(False, reason, 401), method, path, {})
        decision = self._enforce(method, path.strip("/").split("/"), claims)
        decision.claims = claims
        return self._log(decision, method, path, claims)

    def _enforce(self, method: str, seg: list[str], c: dict) -> Decision:
        scopes = set(c.get("scope", "").split())

        def need(scope: str) -> Decision | None:
            if scope not in scopes:
                return Decision(False, f"insufficient-scope: needs {scope}", 403)
            return None

        if method == "GET" and seg[:2] == ["api", "logs"] and len(seg) == 3:
            if (d := need("logs:read")):
                return d
            if seg[2] not in c.get("services", []):
                return Decision(False, f"resource-denied: {seg[2]} is not one of this agent's services", 403)
            return Decision(True, "ok", 200, data=LOGS.get(seg[2], []))
        if method == "POST" and seg[:2] == ["api", "deploy"] and len(seg) == 4:
            env, service = seg[2], seg[3]
            if (d := need(f"deploy:{env}")):
                return d
            if service not in c.get("services", []):
                return Decision(False, f"resource-denied: {service} is not one of this agent's services", 403)
            if env == "prod" and "act" not in c:
                return Decision(False, "human-approval-required: prod deploy needs a delegated token", 403)
            return Decision(True, "ok", 200, data={"deployed": service, "env": env,
                                                    "on_behalf_of": c["sub"] if "act" in c else None})
        if method == "GET" and seg[:2] == ["api", "customers"] and len(seg) == 3:
            if (d := need("customers:read")):
                return d
            cust = CUSTOMERS.get(seg[2])
            if cust is None:
                return Decision(False, "not-found", 404)
            if cust["region"] not in c.get("regions", []):
                return Decision(False, f"resource-denied: customer is in {cust['region']}, token covers "
                                f"{','.join(c.get('regions', [])) or 'no region'}", 403)
            return Decision(True, "ok", 200, data={"id": seg[2], **cust})
        if method == "GET" and seg == ["api", "vault"]:
            if (d := need("vault:list")):
                return d
            return Decision(True, "ok", 200, data=sorted(VAULT))
        if method == "GET" and seg[:2] == ["api", "vault"] and len(seg) == 3:
            if (d := need("vault:read")):
                return d
            if "act" not in c:
                return Decision(False, "human-approval-required: secrets are read on behalf of a person", 403)
            if seg[2] not in VAULT:
                return Decision(False, "not-found", 404)
            return Decision(True, "ok", 200, data={"item": seg[2], "value": VAULT[seg[2]][:4] + "…(masked)"})
        return Decision(False, "no-such-route", 404)

    def _log(self, d: Decision, method: str, path: str, claims: dict) -> Decision:
        self.audit.append({
            "seq": len(self.audit) + 1, "t": self.auth.now(), "call": f"{method} /{path.strip('/')}",
            "agent": (claims.get("act") or {}).get("sub") or claims.get("client_id"),
            "subject": claims.get("sub"), "allowed": d.allowed, "reason": d.reason,
            "jti": claims.get("jti")})
        return d
