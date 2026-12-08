"""Agent-trace diagnosis: signatures with a fixed priority, correlated to the transcript line that explains the change."""
from __future__ import annotations

import re
from typing import Any

from . import llm
from .analyze import sentences_for

SIGS: list[tuple[str, str, str, str, str]] = [
    ("tenant_mismatch", r"reason=tenant_mismatch|AADSTS700016",
     "The token comes from one identity tenant but the connector is registered against another, so the isolation guard refuses every call.",
     "Re-register the connector with the customer's current tenant id, re-consent the scopes, then replay the recorded tickets. The rebind changes their identity setup: get their approval first.",
     "tenant_change"),
    ("insufficient_scope", r"reason=insufficient_scope|Authorization_RequestDenied|AADSTS65001",
     "The connector was not consented the permission this tool needs.", "Ask the customer's admin to consent the missing scope, nothing broader.", ""),
    ("account_disabled", r"reason=account_disabled",
     "The request targets a disabled (offboarded) account; refusing is the correct behaviour.", "No fix needed. Tell the requester the account is offboarded.", "offboarding"),
    ("conditional_access", r"AADSTS53003|conditional access",
     "A conditional-access policy blocks the service principal.", "Exclude the connector's service principal from the policy for the named locations only.", ""),
    ("mfa_required", r"AADSTS50076|AADSTS50079",
     "The user must complete MFA; the agent cannot reset around it.", "Have the user enroll MFA, then retry.", "mfa"),
    ("secret_expired", r"AADSTS7000222|client secret.*expired",
     "The connector's client secret expired.", "Rotate the secret and store the new one in the tenant's vault entry.", ""),
    ("rate_limited", r"status=429|rate limit",
     "The upstream throttled the agent; retries are already backing off.", "Lower the connector's request rate; no customer action.", ""),
]


def diagnose(tenant: dict[str, Any], log: str) -> dict[str, Any]:
    lines = [(i + 1, ln) for i, ln in enumerate(log.splitlines()) if ln.strip()]
    hits: dict[str, list[tuple[int, str]]] = {}
    for n, ln in lines:
        for cause, rx, *_ in SIGS:
            if re.search(rx, ln, re.I):
                hits.setdefault(cause, []).append((n, ln))
    if not hits:
        return {"cause": "inconclusive" if lines else "no_log", "lines": len(lines), "failures": 0, "also_seen": [], "evidence": [],
                "meaning": "No known signature matches these lines.", "fix": "Collect the trace id and the failing tool call, then add a signature.", "note": None}
    order = [s[0] for s in SIGS]
    cause = next(c for c in order if c in hits and (c != "rate_limited" or len(hits) == 1))
    sig = next(s for s in SIGS if s[0] == cause)
    note = None
    if sig[4]:
        found = sentences_for(tenant, sig[4])
        if found:
            note = {"id": found[0]["id"], "ts": found[0]["ts"], "quote": found[0]["text"]}
    return {"cause": cause, "lines": len(lines), "failures": len(hits[cause]), "also_seen": [c for c in hits if c != cause],
            "evidence": [{"n": n, "line": ln} for n, ln in hits[cause][:4]], "meaning": sig[2], "fix": sig[3], "note": note}


def narrate(res: dict[str, Any], visitor: str = "") -> dict[str, str]:
    """Customer-facing wording. A model reply is kept only if it names the cause; otherwise the rule text is used."""
    base = f"{res['meaning']} {res['fix']}"
    if res["cause"] in ("inconclusive", "no_log"):
        return {"text": base, "source": llm.source_label(None)}
    key = {"tenant_mismatch": "tenant", "insufficient_scope": "permission", "account_disabled": "disabled",
           "conditional_access": "policy", "mfa_required": "mfa", "secret_expired": "secret", "rate_limited": "limit"}[res["cause"]]
    reply = llm.chat("You write two short plain-English sentences for a non-technical business owner. No jargon, no IDs. "
                     f"Use the word '{key}'.", f"Cause: {res['meaning']} Planned fix: {res['fix']}", visitor, max_tokens=120)
    if reply and key in reply.text.lower():
        return {"text": reply.text, "source": llm.source_label(reply)}
    return {"text": base, "source": llm.source_label(reply, used_fallback=reply is not None)}
