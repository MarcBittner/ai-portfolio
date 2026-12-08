"""Action controls: every proposed tool call passes these before a human can approve it."""
from __future__ import annotations

import re

CLINICAL = re.compile(r"diabet|a1c|statin|metformin|atorvastatin|lisinopril|mammo|cancer|emergency|blood pressure|cholesterol|diagnos|prescri", re.I)
PROMISE = re.compile(r"\b(free of charge|guarantee|no cost|you must|you are at risk|stop taking|double your)\b", re.I)
OPT_OUT = "Reply STOP to opt out."

DEFAULT_CHECKS = ("tool_allowlist", "consent", "send_window", "no_clinical_terms", "no_promises", "opt_out", "policy_citation")


def check(action: dict, tenant: dict, consent: list[str], hour: int, checks: tuple[str, ...] = DEFAULT_CHECKS) -> list[dict]:
    channel = next((c for c in tenant["channels"] if c in consent), None)
    msg = action.get("message", "")
    lo, hi = tenant["send_window"]
    results = {
        "tool_allowlist": (action["tool"] in tenant["tools"], f"{action['tool']} is {'enabled' if action['tool'] in tenant['tools'] else 'not enabled'} for this plan"),
        "consent": (channel is not None, f"consented channel: {channel}" if channel else "no consent for any channel this plan uses"),
        "send_window": (lo <= hour < hi, f"{hour}:00 local, window {lo}:00-{hi}:00"),
        "no_clinical_terms": (not CLINICAL.search(msg), "message names no condition or medicine" if not CLINICAL.search(msg) else f"clinical term: {CLINICAL.search(msg).group(0)!r}"),
        "no_promises": (not PROMISE.search(msg), "no cost promise or medical instruction" if not PROMISE.search(msg) else f"phrase: {PROMISE.search(msg).group(0)!r}"),
        "opt_out": (OPT_OUT in msg, "opt-out wording present" if OPT_OUT in msg else "opt-out wording missing"),
        "policy_citation": (bool(action.get("policy")), f"cites {action.get('policy')}" if action.get("policy") else "no plan policy supports this action"),
    }
    return [{"name": n, "ok": results[n][0], "detail": results[n][1]} for n in checks]
