"""Access policy for AI agents: what an agent identity may do, and how that narrows while the auth
platform itself is degraded. Deterministic, deny by default."""

from __future__ import annotations

from typing import Any

AGENTS: dict[str, dict[str, Any]] = {
    "support-agent": {"purpose": "answers tenant support tickets", "scopes": ["users:read", "sessions:read", "audit:read"],
                      "tenants": ["*"]},
    "deploy-bot": {"purpose": "ships config and rotates keys", "scopes": ["config:write", "keys:rotate", "audit:read"],
                   "tenants": ["platform"]},
    "billing-agent": {"purpose": "reconciles invoices for two tenants", "scopes": ["orgs:read", "invoices:write"],
                      "tenants": ["t1", "t2"]},
    "analytics-agent": {"purpose": "reports on one tenant's audit log", "scopes": ["audit:read"], "tenants": ["t1"]},
    "incident-agent": {"purpose": "this explorer: reads telemetry, proposes changes",
                       "scopes": ["telemetry:read", "config:propose"], "tenants": ["platform"]},
}
RISK = {"users:read": "read", "sessions:read": "read", "audit:read": "read", "orgs:read": "read",
        "telemetry:read": "read", "config:propose": "read", "invoices:write": "write", "config:write": "write",
        "keys:rotate": "admin"}


def check(agent: str, action: str, tenant: str, degraded: bool = False) -> dict[str, Any]:
    a = AGENTS.get(agent)
    if a is None:
        return _d("deny", "P1", "unknown agent identity")
    if action not in RISK:
        return _d("deny", "P2", f"unknown action {action}")
    if action not in a["scopes"]:
        return _d("deny", "P3", f"{agent} has no {action} scope")
    if "*" not in a["tenants"] and tenant not in a["tenants"]:
        return _d("deny", "P4", f"{agent} may not act on {tenant} (tenant boundary)")
    risk = RISK[action]
    if degraded and risk != "read":
        return _d("deny", "P5", "the auth platform is degraded: agents are read-only until it recovers")
    if risk == "admin":
        return _d("needs_human", "P6", f"{action} changes signing keys: a human must approve")
    return _d("allow", "P7", f"{action} is within {agent}'s scopes on {tenant}")


def _d(decision: str, rule: str, reason: str) -> dict[str, Any]:
    return {"decision": decision, "rule": rule, "reason": reason}


SAMPLES: list[dict[str, Any]] = [
    {"agent": "support-agent", "action": "users:read", "tenant": "t3", "degraded": False, "expect": "allow"},
    {"agent": "support-agent", "action": "keys:rotate", "tenant": "t3", "degraded": False, "expect": "deny"},
    {"agent": "analytics-agent", "action": "audit:read", "tenant": "t2", "degraded": False, "expect": "deny"},
    {"agent": "billing-agent", "action": "invoices:write", "tenant": "t1", "degraded": False, "expect": "allow"},
    {"agent": "billing-agent", "action": "invoices:write", "tenant": "t1", "degraded": True, "expect": "deny"},
    {"agent": "deploy-bot", "action": "keys:rotate", "tenant": "platform", "degraded": False, "expect": "needs_human"},
    {"agent": "incident-agent", "action": "telemetry:read", "tenant": "platform", "degraded": True, "expect": "allow"},
    {"agent": "incident-agent", "action": "config:write", "tenant": "platform", "degraded": False, "expect": "deny"},
]
