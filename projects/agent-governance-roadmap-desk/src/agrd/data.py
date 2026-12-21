"""Synthetic design-partner asks, integrations, policies and baseline metrics."""

STAGES = ("discovery", "policy", "assurance")

ASKS = [
    {"id": "A1", "title": "Find every coding agent running on laptops", "stage": "discovery", "integration": "mdm",
     "partners": 5, "arr_k": 900, "impact": 3, "effort": 5, "confidence": 0.7,
     "quote": "We cannot write a rule for an agent we do not know exists.", "metric": "agents_discovered_pct"},
    {"id": "A2", "title": "One owner and risk tier per agent, synced from the identity provider", "stage": "discovery",
     "integration": "idp", "partners": 4, "arr_k": 700, "impact": 2, "effort": 3, "confidence": 0.9,
     "quote": "Every agent needs a named human or it fails our review.", "metric": "agents_with_owner_pct"},
    {"id": "A3", "title": "Tool allowlists per agent, enforced in the agent's own settings", "stage": "policy",
     "integration": "coding_agent", "partners": 6, "arr_k": 1100, "impact": 3, "effort": 3, "confidence": 0.8,
     "quote": "A policy PDF does not stop anything. It has to hold where the agent runs.",
     "metric": "policies_enforced_pct"},
    {"id": "A4", "title": "MCP server approval list with drift detection", "stage": "policy", "integration": "mcp",
     "partners": 5, "arr_k": 850, "impact": 3, "effort": 4, "confidence": 0.6,
     "quote": "Developers add MCP servers faster than we can review them.", "metric": "policy_drift_hours"},
    {"id": "A5", "title": "Audit-ready evidence pack per agent, per quarter", "stage": "assurance",
     "integration": "cloud_logs", "partners": 7, "arr_k": 1300, "impact": 3, "effort": 4, "confidence": 0.8,
     "quote": "The auditor asks what the agent did, not what it was allowed to do.",
     "metric": "evidence_minutes"},
    {"id": "A6", "title": "Cloud-hosted agents: apply the same rules on AWS and Azure", "stage": "policy",
     "integration": "cloud_logs", "partners": 3, "arr_k": 600, "impact": 2, "effort": 5, "confidence": 0.5,
     "quote": "Half our agents are not on laptops.", "metric": "policies_enforced_pct"},
    {"id": "A7", "title": "Rollout guide and config templates for partners and integrators", "stage": "assurance",
     "integration": "coding_agent", "partners": 4, "arr_k": 400, "impact": 1, "effort": 1, "confidence": 0.9,
     "quote": "Our integrator needs a repeatable install, not a call.", "metric": "days_to_first_policy"},
    {"id": "A8", "title": "Slack digest of denied agent calls", "stage": "assurance", "integration": "chat",
     "partners": 1, "arr_k": 120, "impact": 1, "effort": 2, "confidence": 0.5,
     "quote": "Nice to have.", "metric": "evidence_minutes"},
]

INTEGRATIONS = {
    "coding_agent": {"name": "Coding agents (settings, hooks, permissions)", "market": 5, "enforce": True,
                     "controls": ["tool allowlist", "path scope", "command deny list"]},
    "mcp": {"name": "MCP servers", "market": 4, "enforce": True, "controls": ["server allowlist", "tool allowlist"]},
    "idp": {"name": "Identity (OIDC, SCIM, Okta, Entra)", "market": 5, "enforce": False,
            "controls": ["owner sync", "group to risk tier"]},
    "mdm": {"name": "Device management (Jamf, Intune)", "market": 4, "enforce": True,
            "controls": ["settings file push", "agent inventory"]},
    "cloud_logs": {"name": "Cloud audit logs (AWS, Azure)", "market": 4, "enforce": False,
                   "controls": ["decision log export", "evidence query"]},
    "chat": {"name": "Chat notifications", "market": 2, "enforce": False, "controls": ["digest"]},
}

POLICIES = {
    "P1": {"text": "Agents may only call tools on their approved list.", "needs": "tool allowlist"},
    "P2": {"text": "Agents may only touch data in their declared scopes.", "needs": "path scope"},
    "P3": {"text": "Only approved MCP servers may be connected.", "needs": "server allowlist"},
    "P4": {"text": "Every agent has a named human owner.", "needs": "owner sync"},
    "P5": {"text": "Every agent decision is kept for audit.", "needs": "decision log export"},
}

METRICS = {
    "agents_discovered_pct": {"label": "Agents discovered vs. estimated fleet", "unit": "%", "now": 41, "target": 85,
                              "higher_is_better": True},
    "agents_with_owner_pct": {"label": "Agents with a named owner", "unit": "%", "now": 58, "target": 95,
                              "higher_is_better": True},
    "policies_enforced_pct": {"label": "Policies enforced at runtime (not just written)", "unit": "%", "now": 33,
                              "target": 80, "higher_is_better": True},
    "policy_drift_hours": {"label": "Time to detect a changed agent config", "unit": "h", "now": 72, "target": 4,
                           "higher_is_better": False},
    "evidence_minutes": {"label": "Time to produce audit evidence for one agent", "unit": "min", "now": 240,
                         "target": 15, "higher_is_better": False},
    "days_to_first_policy": {"label": "Days from contract to first enforced policy", "unit": "d", "now": 21,
                             "target": 5, "higher_is_better": False},
}

AGENTS = {
    "code-review-bot": {"tools": ["read_file", "comment_pr"], "scopes": ["repo/src"], "owner": "a.kim"},
    "release-agent": {"tools": ["read_file", "run_tests", "tag_release"], "scopes": ["repo/src", "repo/release"],
                      "owner": "j.ortiz"},
    "scratch-agent": {"tools": ["read_file", "run_shell"], "scopes": ["repo/tmp"], "owner": None},
}

DEFAULT_WEIGHTS = {"demand": 0.4, "revenue": 0.3, "impact": 0.2, "ease": 0.1}
