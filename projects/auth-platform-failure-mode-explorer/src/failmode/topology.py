"""Synthetic auth platform: components, request flows and tenants. All fictional."""

from __future__ import annotations

NODES: dict[str, dict] = {
    "edge": {"label": "Edge / load balancer", "layer": 0, "tech": "ALB + CDN"},
    "api": {"label": "API gateway", "layer": 1, "tech": "Kubernetes (EKS)"},
    "authn": {"label": "Authentication service", "layer": 2, "tech": "TypeScript, EKS"},
    "authz": {"label": "Authorization service", "layer": 2, "tech": "TypeScript, EKS"},
    "directory": {"label": "Directory sync", "layer": 2, "tech": "TypeScript, EKS"},
    "audit": {"label": "Audit log pipeline", "layer": 2, "tech": "SQS + workers"},
    "ratelimit": {"label": "Rate limiter", "layer": 3, "tech": "Redis"},
    "jwks": {"label": "Signing keys + JWKS", "layer": 3, "tech": "KMS + CDN-cached endpoint"},
    "sessions": {"label": "Session store", "layer": 3, "tech": "Redis"},
    "db": {"label": "Primary database", "layer": 4, "tech": "Aurora Postgres + replica"},
    "idp": {"label": "Customer identity providers", "layer": 4, "tech": "external (SAML / OIDC)"},
}

EDGES: list[tuple[str, str]] = [
    ("edge", "api"), ("api", "authn"), ("api", "authz"), ("api", "directory"), ("api", "audit"),
    ("api", "ratelimit"), ("authn", "jwks"), ("authn", "sessions"), ("authn", "db"),
    ("authn", "idp"), ("authz", "db"), ("authz", "jwks"), ("directory", "idp"), ("directory", "db"),
]

SLO_PCT = 99.99
SLO_WINDOW_DAYS = 30
BUDGET_MIN = (1 - SLO_PCT / 100) * SLO_WINDOW_DAYS * 24 * 60

# mode: hard | cached:<minutes> | optional | partial:<share still served>
FLOWS: dict[str, dict] = {
    "token_verify": {"label": "Verify an access token", "weight": 0.35, "needs": "any",
                     "deps": {"api": "hard", "ratelimit": "hard", "jwks": "hard"}},
    "authz_check": {"label": "Permission check", "weight": 0.25, "needs": "any",
                    "deps": {"api": "hard", "authz": "hard", "ratelimit": "hard", "jwks": "hard",
                             "db": "cached:5"}},
    "session_refresh": {"label": "Refresh a session", "weight": 0.20, "needs": "any",
                        "deps": {"api": "hard", "authn": "hard", "ratelimit": "hard", "jwks": "hard",
                                 "sessions": "hard", "idp": "cached:15"}},
    "sso_login": {"label": "Single sign-on login", "weight": 0.10, "needs": "sso",
                  "deps": {"api": "hard", "authn": "hard", "ratelimit": "hard", "jwks": "hard",
                           "sessions": "hard", "idp": "hard", "db": "hard"}},
    "password_login": {"label": "Password / magic-link login", "weight": 0.05, "needs": "no_sso",
                       "deps": {"api": "hard", "authn": "hard", "ratelimit": "hard", "jwks": "hard",
                                "sessions": "hard", "db": "hard"}},
    "audit_events": {"label": "Write an audit event", "weight": 0.03, "needs": "any",
                     "deps": {"api": "hard", "audit": "hard", "ratelimit": "hard"}},
    "directory_sync": {"label": "Directory sync", "weight": 0.02, "needs": "sso",
                       "deps": {"api": "hard", "directory": "hard", "ratelimit": "hard", "idp": "hard",
                                "db": "hard"}},
}

TENANTS: dict[str, dict] = {
    "t1": {"label": "AI assistant app", "share": 0.30, "idp": "okta"},
    "t2": {"label": "Payments platform", "share": 0.20, "idp": "azure"},
    "t3": {"label": "Developer tools company", "share": 0.15, "idp": "okta"},
    "t4": {"label": "HR suite", "share": 0.15, "idp": "google"},
    "t5": {"label": "Agent marketplace", "share": 0.12, "idp": "none"},
    "t6": {"label": "Health records SaaS", "share": 0.08, "idp": "azure"},
}


def uses(tenant: dict, flow: dict) -> bool:
    sso = tenant["idp"] != "none"
    return flow["needs"] == "any" or (flow["needs"] == "sso") == sso
