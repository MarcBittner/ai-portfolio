"""Agent configuration schema, the wizard's validation rules and the two deployment profiles."""

from __future__ import annotations

from copy import deepcopy

MODULES = {
    "intel": "Threat intelligence: STIX/TAXII indicators and MITRE ATT&CK techniques",
    "exposure": "Exposure validation: open exposures, assets and internet reachability",
    "risk": "Risk register: prioritisation scores, owners and briefings",
}

TOOLS = {
    "match_intel": {"module": "intel", "write": False, "summary": "Match structured indicators and techniques to exposures"},
    "rank_exposures": {"module": "exposure", "write": False, "summary": "Score and order open exposures"},
    "assemble_briefing": {"module": "risk", "write": False, "summary": "Assemble cited evidence facts for a briefing"},
    "publish_package": {"module": "exposure", "write": True, "summary": "Publish a hunt package or briefing to the SOC queue"},
}

GUARDRAIL_MODES = ["strict"]
MODEL_LANES = ["gateway", "local"]
SCOPES = ["tenant", "platform"]


def default_configs() -> dict[str, dict]:
    return {
        "triage-agent": {
            "id": "triage-agent",
            "name": "Exposure triage agent",
            "scope": "tenant",
            "modules": ["intel", "exposure"],
            "tools": ["match_intel", "rank_exposures"],
            "require_approval": False,
            "quarantine_untrusted_text": True,
            "model": "local",
            "max_steps": 8,
        },
        "hunt-agent": {
            "id": "hunt-agent",
            "name": "Hunt package agent",
            "scope": "tenant",
            "modules": ["intel", "exposure"],
            "tools": ["match_intel", "rank_exposures", "publish_package"],
            "require_approval": True,
            "quarantine_untrusted_text": True,
            "model": "local",
            "max_steps": 8,
        },
        "briefing-agent": {
            "id": "briefing-agent",
            "name": "SOC briefing agent",
            "scope": "tenant",
            "modules": ["intel", "exposure", "risk"],
            "tools": ["match_intel", "rank_exposures", "assemble_briefing", "publish_package"],
            "require_approval": True,
            "quarantine_untrusted_text": True,
            "model": "gateway",
            "max_steps": 8,
        },
    }


def validate_config(config: dict, configured_by_role: str = "tenant-admin") -> list[str]:
    """The rules the wizard and the API both enforce. Empty list means a saveable configuration."""
    errors: list[str] = []
    if not isinstance(config, dict):
        return ["configuration must be an object"]
    ident = str(config.get("id") or "").strip()
    name = str(config.get("name") or "").strip()
    if not ident or len(ident) > 48 or not all(ch.isalnum() or ch in "-_" for ch in ident):
        errors.append("id must be 1-48 characters of letters, digits and hyphens")
    if not name or len(name) > 80:
        errors.append("name must be 1-80 characters")
    scope = config.get("scope", "tenant")
    if scope not in SCOPES:
        errors.append(f"scope must be one of: {', '.join(SCOPES)}")
    if scope == "platform" and configured_by_role != "tenant-admin":
        errors.append("platform scope is reserved for the tenant-admin role")
    modules = config.get("modules")
    if not isinstance(modules, list) or not modules:
        errors.append("enable at least one module")
        modules = []
    for module in modules:
        if module not in MODULES:
            errors.append(f"unknown module: {module}")
    tools = config.get("tools")
    if not isinstance(tools, list) or not tools:
        errors.append("enable at least one tool")
        tools = []
    for tool in tools:
        meta = TOOLS.get(tool)
        if meta is None:
            errors.append(f"unknown tool: {tool}")
            continue
        if meta["module"] not in modules:
            errors.append(f"tool {tool} needs the {meta['module']} module")
        if meta["write"] and not config.get("require_approval", False):
            errors.append(f"write tool {tool} requires human approval")
    if "intel" in modules and not config.get("quarantine_untrusted_text", False):
        errors.append("untrusted feed text quarantine cannot be turned off while the intel module is enabled")
    if config.get("model", "gateway") not in MODEL_LANES:
        errors.append(f"model lane must be one of: {', '.join(MODEL_LANES)}")
    if config.get("quarantine_untrusted_text") not in (True, False):
        errors.append("quarantine_untrusted_text must be true or false")
    max_steps = config.get("max_steps", 8)
    if not isinstance(max_steps, int) or not 1 <= max_steps <= 12:
        errors.append("max_steps must be an integer from 1 to 12")
    return errors


def sanitized_config(config: dict) -> dict:
    return {
        "id": str(config.get("id", "")).strip(),
        "name": str(config.get("name", "")).strip(),
        "scope": config.get("scope", "tenant"),
        "modules": list(config.get("modules", [])),
        "tools": list(config.get("tools", [])),
        "require_approval": bool(config.get("require_approval", False)),
        "quarantine_untrusted_text": bool(config.get("quarantine_untrusted_text", False)),
        "model": config.get("model", "gateway"),
        "max_steps": int(config.get("max_steps", 8)),
    }


def _common_profile() -> dict:
    return {
        "image": "exposure-agent-control-plane:same-image",
        "health": "GET /health -> 200",
        "config_schema": "agent config validated by the same rules in both modes",
        "permissions": "roles viewer < analyst < responder < tenant-admin",
        "guardrails": "untrusted feed text quarantine + citation check on model replies",
    }


def deployment_profile(mode: str, tenant_count: int = 3) -> dict:
    """One image, two deployment shapes. Pure function so both the API and the eval can call it."""
    if mode not in ("saas", "on-prem"):
        raise ValueError("mode must be 'saas' or 'on-prem'")
    common = _common_profile()
    if mode == "saas":
        return {
            **common,
            "mode": "saas",
            "tenancy": {
                "shape": "multi-tenant",
                "tenants": tenant_count,
                "isolation": "tenant id from the OIDC org claim; every read and write is scoped by the request guard",
            },
            "auth": {"provider": "oidc", "tenant_claim": "org_id", "role_claim": "groups"},
            "model": {"route": "shared gateway", "endpoint_env": "LLM_GATEWAY_URL", "per_tenant_budget": True},
            "intel": {"sync": "taxii-poll", "interval_minutes": 15, "feeds": "STIX 2.1 bundle over TAXII 2.1"},
            "storage": {"engine": "postgres", "tenant_key": "tenant_id", "backups": "daily"},
            "telemetry": {"export": "otlp", "redact": ["feed_untrusted_text"]},
            "egress": ["model gateway", "taxii collection"],
        }
    return {
        **common,
        "mode": "on-prem",
        "tenancy": {
            "shape": "single-tenant install",
            "tenants": 1,
            "isolation": "one namespace per install; the same request guard rejects any other tenant id",
        },
        "auth": {"provider": "oidc", "tenant_claim": "static install tenant", "role_claim": "groups"},
        "model": {"route": "local model endpoint", "endpoint_env": "LOCAL_MODEL_URL", "per_tenant_budget": False},
        "intel": {"sync": "offline bundle import", "interval_minutes": 0, "feeds": "STIX 2.1 bundle from file or upload"},
        "storage": {"engine": "postgres", "tenant_key": "deployment", "backups": "customer managed"},
        "telemetry": {"export": "otlp-local", "redact": ["feed_untrusted_text"]},
        "egress": ["local model endpoint only"],
    }


def module_catalog() -> list[dict]:
    return [{"id": key, "summary": value} for key, value in MODULES.items()]


def tool_catalog() -> list[dict]:
    return [{"id": key, **deepcopy(value)} for key, value in TOOLS.items()]
