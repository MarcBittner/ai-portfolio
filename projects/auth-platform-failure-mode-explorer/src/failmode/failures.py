"""Failure catalog and mitigations. Each mitigation states its assumption and is simulated before and after."""

from __future__ import annotations

from typing import Any

from .topology import TENANTS

ALL = sorted(TENANTS)


def _okta() -> list[str]:
    return [t for t, v in TENANTS.items() if v["idp"] == "okta"]


FAILURES: dict[str, dict[str, Any]] = {
    "idp_outage": {
        "title": "Identity provider outage", "node": "idp", "fail": 1.0, "duration": 30,
        "scope": _okta(), "mitigations": ["extend_idp_grace", "magic_link_breakglass"],
        "summary": "One customer identity provider stops answering for 30 minutes.",
    },
    "key_rotation": {
        "title": "Token signing key rotation", "node": "jwks", "fail": 0.35, "duration": 10,
        "scope": ALL, "mitigations": ["stage_key_rotation", "short_jwks_ttl"],
        "summary": "A new signing key goes live before verifiers have fetched it; 35% of tokens fail until caches refresh.",
    },
    "rate_limit_storm": {
        "title": "Rate-limit storm", "node": "ratelimit", "fail": 0.5, "duration": 15,
        "scope": ALL, "mitigations": ["per_tenant_limits", "limiter_fail_open_reads"],
        "summary": "One tenant's retry storm saturates the shared limiter; half of all requests are shed for 15 minutes.",
    },
    "session_store_loss": {
        "title": "Session store failover", "node": "sessions", "fail": 1.0, "duration": 6,
        "scope": ALL, "mitigations": ["auto_promote_sessions", "stateless_refresh"],
        "summary": "The session cache loses its primary and takes six minutes to recover.",
    },
    "db_failover": {
        "title": "Primary database failover", "node": "db", "fail": 1.0, "duration": 7,
        "scope": ALL, "mitigations": ["db_proxy", "longer_policy_cache"],
        "summary": "The primary database fails over; writes are unavailable for seven minutes.",
    },
}

MITIGATIONS: dict[str, dict[str, Any]] = {
    "extend_idp_grace": {
        "title": "Extend the IdP revalidation grace from 15 to 60 minutes", "mutating": True,
        "runbook_query": "identity provider outage session refresh grace revalidation",
        "effects": [{"type": "set_mode", "flow": "session_refresh", "node": "idp", "mode": "cached:60"}],
        "assumption": "Existing sessions may be trusted for an hour without asking the IdP; new logins still fail."},
    "magic_link_breakglass": {
        "title": "Enable magic-link break-glass for affected tenants", "mutating": True,
        "runbook_query": "identity provider outage login magic link break glass",
        "effects": [{"type": "set_mode", "flow": "sso_login", "node": "idp", "mode": "partial:0.3"},
                    {"type": "set_mode", "flow": "directory_sync", "node": "idp", "mode": "partial:0.0"}],
        "assumption": "About 30% of SSO logins (admins and users with a verified email) can use the fallback."},
    "stage_key_rotation": {
        "title": "Publish the new key one cache TTL before signing with it", "mutating": True,
        "runbook_query": "signing key rotation jwks publish before sign staged",
        "effects": [{"type": "scale_fail", "by": 0.0}],
        "assumption": "Every verifier honours the JWKS cache-control header."},
    "short_jwks_ttl": {
        "title": "Cut the JWKS cache TTL from 10 minutes to 2", "mutating": True,
        "runbook_query": "jwks cache ttl stale key refresh",
        "effects": [{"type": "scale_duration", "by": 0.2}],
        "assumption": "The JWKS endpoint can absorb five times the fetch rate."},
    "per_tenant_limits": {
        "title": "Key the limiter per tenant and shed the noisy tenant", "mutating": True,
        "runbook_query": "rate limit storm noisy tenant per tenant limit shed",
        "effects": [{"type": "isolate", "tenants": ["t5"]}],
        "assumption": "The storm comes from one tenant (agent marketplace)."},
    "limiter_fail_open_reads": {
        "title": "Let the limiter fail open on token verification and permission checks", "mutating": True,
        "runbook_query": "rate limiter redis saturated fail open read paths",
        "effects": [{"type": "set_mode", "flow": "token_verify", "node": "ratelimit", "mode": "optional"},
                    {"type": "set_mode", "flow": "authz_check", "node": "ratelimit", "mode": "optional"}],
        "assumption": "Read paths are cheap enough to run unthrottled for a while; abuse protection drops."},
    "auto_promote_sessions": {
        "title": "Automate replica promotion for the session store", "mutating": True,
        "runbook_query": "session store redis failover promote replica",
        "effects": [{"type": "scale_duration", "by": 0.3}],
        "assumption": "Replication lag at failover is under one second."},
    "stateless_refresh": {
        "title": "Allow signed refresh tokens while the session store is down", "mutating": True,
        "runbook_query": "session store down refresh token stateless signed",
        "effects": [{"type": "set_mode", "flow": "session_refresh", "node": "sessions", "mode": "partial:0.7"}],
        "assumption": "Revocation checks are skipped for up to ten minutes."},
    "db_proxy": {
        "title": "Put a connection proxy in front of the database", "mutating": True,
        "runbook_query": "database failover connection proxy reconnect pool",
        "effects": [{"type": "scale_duration", "by": 0.4}],
        "assumption": "The proxy cuts client reconnect time from about 7 minutes to under 3."},
    "longer_policy_cache": {
        "title": "Raise the permission-check cache TTL from 5 to 15 minutes", "mutating": True,
        "runbook_query": "database failover policy cache ttl permission check stale",
        "effects": [{"type": "set_mode", "flow": "authz_check", "node": "db", "mode": "cached:15"}],
        "assumption": "A revoked permission may stay valid for up to 15 minutes."},
}


def resolve(failure_key: str, mitigation_keys: list[str]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    f = FAILURES[failure_key]
    allowed = set(f["mitigations"])
    return f, [MITIGATIONS[k] for k in mitigation_keys if k in allowed]
