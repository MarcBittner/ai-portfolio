"""Rule thresholds, the severity rubric and the remediation each finding class proposes.
Severity is decided here, in code; the model only phrases the explanation."""
from __future__ import annotations

SEV_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}
COARSE_DORMANT = {"priv": 60, "read": 150}
DORMANT = {"priv": 90, "read": 180}
EXCESS_MAX_USED = 0.34
EXCESS_MIN_PERMS = 4
LEAVE_DRILL_WINDOW = 100

TITLES = {
    "terminated-active": "Access still live after the person left",
    "dormant": "Privileged access nobody is using",
    "excessive": "Granted far more than is used",
    "orphaned": "Non-human identity with no accountable owner",
    "token-hygiene": "Credential that never expires",
    "mcp-tool-excess": "Agent granted risky tools it has never called",
    "shared-credential": "One credential used by several people",
    "sod": "Toxic combination: create and approve",
}


def severity(cls: str, grant: dict, ctx: dict) -> tuple[str, str]:
    priv = grant["level"] >= 2
    if cls == "terminated-active":
        if ctx.get("post_termination_events"):
            return "critical", f"{ctx['post_termination_events']} actions after the termination date: live use, not just stale access"
        return "high", "stale access of a departed person, no use after termination"
    if cls == "dormant":
        return ("high", "write or admin rights on a production system") if priv else ("medium", "read-only access")
    if cls == "excessive":
        return ("high", "admin-level role, so the unused share is blast radius") if grant["level"] >= 3 \
            else ("medium", "write role with unused permissions")
    if cls == "orphaned":
        if ctx.get("kind") == "agent":
            return "high", "an autonomous agent can still act and nobody answers for it"
        return "medium", "a service account with no accountable owner"
    if cls == "token-hygiene":
        return "medium", "a leaked token stays valid forever"
    if cls == "mcp-tool-excess":
        return "high", "shell, file-write and open-fetch tools turn one prompt injection into code execution or exfiltration"
    if cls == "shared-credential":
        return "medium", "actions cannot be attributed to a person"
    if cls == "sod":
        return "high", "one person controls both halves of a payment"
    return "low", ""


def remedy(cls: str, grant: dict, used: list[str]) -> dict:
    if cls == "excessive" or cls == "mcp-tool-excess":
        keep = used if cls == "excessive" else [p for p in grant["perms"] if p not in ("shell.exec", "fs.write", "http.fetch_any", "db.write")]
        return {"action": "narrow", "keep": keep, "text": f"narrow {grant['role']} to {', '.join(keep) or 'nothing'}"}
    if cls == "token-hygiene":
        return {"action": "set_expiry", "days": 30, "text": "give the token a 30-day expiry and rotate"}
    if cls == "shared-credential":
        return {"action": "set_expiry", "days": 7, "text": "expire in 7 days and re-issue one token per person"}
    return {"action": "revoke", "text": f"revoke {grant['role']} on {grant['app']}"}
