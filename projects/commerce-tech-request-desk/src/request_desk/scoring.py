from __future__ import annotations

import math
from datetime import date, timedelta
from typing import Any

AREAS = ("storefront", "subscriptions", "customer-service", "fulfillment", "finance", "it-security")
RESERVE = 0.25


def score(r: dict[str, Any]) -> dict[str, Any]:
    annual = r["revenue_at_risk_month"] * 12 + r["savings_month"] * 12
    value = annual / 10_000 + r["customers_affected"] / 500
    if r["compliance"]:
        value += 40
    if r["outage_risk"]:
        value += 25
    effort = max(r["effort_days"], 1)
    s = round(value / math.sqrt(effort), 1)
    reasons = []
    if annual:
        reasons.append(f"${annual:,.0f} a year of revenue or cost at stake")
    if r["customers_affected"]:
        reasons.append(f"{r['customers_affected']:,} customers touched")
    if r["compliance"]:
        reasons.append("compliance or privacy duty")
    if r["outage_risk"]:
        reasons.append("revenue-critical system can fail")
    reasons.append(f"{effort} engineering days")
    return {"score": s, "reasons": reasons}


def route(r: dict[str, Any]) -> dict[str, str]:
    if r["kind"] == "question":
        return {"route": "answer", "why": "No build needed: answer from the runbook and close it."}
    if r["compliance"] or r["outage_risk"]:
        return {"route": "build", "why": "Risk work stays with engineering, with a tested recovery step."}
    if r["repeatable"] and r["effort_days"] > 10:
        return {"route": "buy", "why": "Repeatable work over 10 days: compare a vendor before building."}
    if r["repeatable"] and r["human_judgment"] == "low":
        return {"route": "automate", "why": "Repeatable, low judgment: a workflow or AI agent with a review step."}
    if r["human_judgment"] == "high":
        return {"route": "human", "why": "Judgment-heavy: keep a person in the loop, give them better data."}
    return {"route": "build", "why": "Custom to this business and not repeatable: build it."}


def plan(items: list[dict[str, Any]], capacity_days: int, start: date) -> dict[str, Any]:
    usable = capacity_days * (1 - RESERVE)
    ranked = sorted(items, key=lambda i: (-i["score"], i["effort_days"], i["id"]))
    used = 0.0
    scheduled, deferred = [], []
    for i in ranked:
        if i["route"] == "answer":
            continue
        if used + i["effort_days"] <= usable:
            begin = start + timedelta(days=round(used * 7 / 5))
            used += i["effort_days"]
            end = start + timedelta(days=round(used * 7 / 5))
            scheduled.append({**i, "start": begin.isoformat(), "end": end.isoformat()})
        else:
            deferred.append({**i, "why_deferred": f"needs {i['effort_days']} days, {max(usable - used, 0):.0f} left"})
    return {
        "capacity_days": capacity_days,
        "reserve_days": round(capacity_days * RESERVE, 1),
        "planned_days": round(used, 1),
        "scheduled": scheduled,
        "deferred": deferred,
        "note": f"{int(RESERVE * 100)}% of capacity is held back for incidents and keep-the-lights-on work.",
    }
