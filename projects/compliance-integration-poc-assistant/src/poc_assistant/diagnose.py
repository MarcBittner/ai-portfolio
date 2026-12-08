"""Connector call log -> root cause. Rules decide; a model may only reword, and is checked against the evidence."""

from __future__ import annotations

import re
from typing import Any

from . import llm

CAUSES = {
    "scp_explicit_deny": "An organization-level service control policy explicitly denies the action, so no role permission can allow it.",
    "trust_policy": "The role's trust policy does not let the connector assume it (principal or external id does not match).",
    "missing_scope": "The credential works but was not granted the permission this check needs.",
    "sso_not_authorized": "The organization enforces single sign-on and this credential has not been authorized for it.",
    "admin_consent": "The tenant administrator has not consented to the app's permissions.",
    "ip_allowlist": "The call comes from an address outside the customer's allow list.",
    "token_expired": "The credential has expired or was revoked.",
    "rate_limited": "The provider is throttling requests; this is temporary, not a permissions problem.",
    "healthy": "The calls succeed; the integration path works.",
    "inconclusive": "The log has no signature of a known failure; capture the full request and response.",
}
PRIORITY = [
    "scp_explicit_deny", "sso_not_authorized", "admin_consent", "trust_policy", "missing_scope",
    "ip_allowlist", "token_expired", "rate_limited",
]
_RULES = {
    "scp_explicit_deny": re.compile(r"explicit deny in a service control policy", re.I),
    "sso_not_authorized": re.compile(r"SAML enforcement|X-GitHub-SSO: required|SAML SSO", re.I),
    "admin_consent": re.compile(r"AADSTS65001|AADSTS90094|admin(istrator)? consent", re.I),
    "trust_policy": re.compile(r"not authorized to perform: sts:AssumeRole\b", re.I),
    "missing_scope": re.compile(r"insufficient_scope|E0000006|missing required scope|Required scope|no identity-based policy allows", re.I),
    "ip_allowlist": re.compile(r"not in (the )?(IP )?allow ?list|AADSTS53003|IP allow ?list", re.I),
    "token_expired": re.compile(r"\b401\b.*(expired|invalid_token|revoked)|token (has )?expired", re.I),
    "rate_limited": re.compile(r"\b429\b|rate limit exceeded|Retry-After", re.I),
}
_OK = re.compile(r"\b200 OK\b")
_ERR = re.compile(r"\b(4\d\d|5\d\d)\b")


def _fix(cause: str, text: str) -> str:
    if cause == "scp_explicit_deny":
        m = re.search(r"perform: (\S+) with an explicit deny", text)
        action = m.group(1) if m else "the denied action"
        return (
            f"Ask the cloud platform team to exempt the read-only role from the policy for {action} "
            "(a condition on the role ARN), or run the connector from the security account."
        )
    if cause == "missing_scope":
        m = re.search(r"scope[:= ]+\"?([\w.:/-]+)", text, re.I)
        return f"Add the permission {m.group(1) if m else 'named in the error'} to the app and have the admin re-approve."
    fixes = {
        "sso_not_authorized": "Install the read-only GitHub App for the organization (app tokens are not blocked by SSO enforcement), or have an admin authorize the token for SSO.",
        "admin_consent": "Ask a global administrator to grant admin consent for the app's listed permissions.",
        "trust_policy": "Check the role's trust policy: the principal must be the connector's account and the external id must match the one in the access request.",
        "ip_allowlist": "Give the customer the connector's egress addresses to add to the allow list.",
        "token_expired": "Issue a new credential and rotate the old one; ask for a longer-lived service credential.",
        "rate_limited": "Retry with backoff after the Retry-After interval; no customer action needed.",
        "healthy": "No action; keep this connector in the design.",
        "inconclusive": "Capture the full request and response, and the identity the call ran as.",
    }
    return fixes[cause]


def diagnose(log_text: str) -> dict[str, Any]:
    lines = [ln for ln in (s.strip() for s in log_text.splitlines()) if ln]
    found: dict[str, list[dict[str, Any]]] = {}
    for i, ln in enumerate(lines, 1):
        for cause, rx in _RULES.items():
            if rx.search(ln):
                found.setdefault(cause, []).append({"n": i, "line": ln})
    ranked = [c for c in PRIORITY if c in found]
    if ranked:
        cause, evidence, also = ranked[0], found[ranked[0]][:3], ranked[1:]
        confidence = "high" if len(found[cause]) >= 1 and cause != "rate_limited" else "medium"
    elif lines and any(_OK.search(ln) for ln in lines) and not any(_ERR.search(ln) for ln in lines):
        cause, evidence, also, confidence = "healthy", [{"n": i, "line": ln} for i, ln in enumerate(lines, 1) if _OK.search(ln)][:2], [], "high"
    else:
        cause, evidence, also, confidence = "inconclusive", [], [], "low"
    return {
        "cause": cause,
        "meaning": CAUSES[cause],
        "confidence": confidence,
        "evidence": evidence,
        "also_seen": also,
        "fix": _fix(cause, "\n".join(e["line"] for e in evidence)),
    }


def narrate(result: dict[str, Any], visitor: str = "") -> dict[str, Any]:
    """Model wording is kept only if it quotes a token (status code, action, error code) from the evidence."""
    base = f"{result['meaning']} {result['fix']}"
    if result["cause"] in ("healthy", "inconclusive") and llm.enabled():
        return {"text": base, "source": "offline rules (nothing to explain, model not called)"}
    if not llm.enabled():
        return {"text": base, "source": llm.source_label(None)}
    ev = "; ".join(e["line"] for e in result["evidence"])
    reply = llm.chat(
        "You write two-sentence notes for a pre-sales engineer. State the cause given, mention the evidence, then the fix. No other causes.",
        f"Cause: {result['cause']} ({result['meaning']})\nEvidence: {ev}\nFix: {result['fix']}",
        visitor,
        180,
    )
    toks = {t for t in re.findall(r"[A-Za-z]+:[A-Za-z]+|AADSTS\d+|\b\d{3}\b|SAML|SCP", ev)}
    if reply and toks and any(t.lower() in reply.text.lower() for t in toks):
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
