"""Findings -> incident. Priority is the worst finding; cause is that finding's code."""
from __future__ import annotations

from .spec import CAUSE_OWNER, FEEDS, PRIORITY_SLA, TIER_FACTOR
from .validate import validate

ORDER = {"P1": 0, "P2": 1, "P3": 2, "P4": 3}


def sla(priority: str, tier: str) -> dict:
    fr, res = PRIORITY_SLA[priority]
    f = TIER_FACTOR.get(tier, 1.0)
    return {"first_response_min": int(fr * f), "resolution_min": int(res * f)}


def triage(feed: str, tier: str, text: str) -> dict:
    v = validate(feed, text)
    top = min(v["findings"], key=lambda f: ORDER[f["severity"]])
    pri = top["severity"]
    reasons = [f"{f['code']}: {f['detail']}" for f in v["findings"]]
    return {
        "feed": feed, "feed_label": FEEDS[feed]["label"], "tier": tier,
        "priority": pri, "cause": top["code"], "owner": CAUSE_OWNER[top["code"]],
        "sla": sla(pri, tier), "rows": v["rows"], "findings": v["findings"], "reasons": reasons,
        "injection_ignored": v["injection"],
        "action": "accept and load" if top["code"] == "clean" else "hold the file, do not load",
    }
