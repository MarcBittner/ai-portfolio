"""Deterministic risk score. Weights are in one table; the model never touches a number here."""

from __future__ import annotations

from .reliability import CRITICAL

APPROVE_BELOW = 25
DECLINE_FROM = 60
MIN_COVERAGE = 0.9
RESTRICTED = {"LENDING": 15, "PHARMA": 20, "GIFTCRYPTO": 30}


def core_name(n: str) -> list[str]:
    return [w for w in n.lower().replace("&", "and").split() if w not in {"llc", "inc", "ltd", "corp"}]


def score(sig: dict, missing: set[str]) -> dict:
    """sig: collected signals. missing: sources that returned nothing. Returns contributions, score, tier and why."""
    parts: list[tuple[str, int, str]] = []

    def add(name: str, pts: int, why: str) -> None:
        if pts:
            parts.append((name, pts, why))

    if "domain" not in missing:
        age = sig["domain_age_days"]
        add("young_domain", 25 if age < 30 else 10 if age < 180 else 0, f"domain is {age} days old")
    if "web_fetch" not in missing:
        add("no_refund_policy", 10 if not sig["refund"] else 0, "no refund policy on the page")
        add("no_contact", 10 if not sig["contact"] else 0, "no contact details on the page")
    if "registry" not in missing:
        r = sig["registry"]
        add("not_registered", 20 if not r["found"] else 0, "no registry record")
        if r["found"]:
            add("inactive_entity", 25 if not r["active"] else 0, "registry entity inactive")
            add("name_mismatch", 15 if core_name(r["name"]) != core_name(sig["name"]) else 0, f"registry name '{r['name']}' differs")
    if "reputation" not in missing:
        add("complaints", 15 if sig["complaint_rate"] >= 1.5 else 0, f"complaint rate {sig['complaint_rate']}%")
    if "ai" in sig:
        a = sig["ai"]
        if a["category"] == "UNKNOWN":
            add("category_unclear", 10, "page does not say what is sold")
        elif a["category"] != sig["declared"]:
            add("category_mismatch", 25, f"declared {sig['declared']}, page shows {a['category']}")
        add("restricted_goods", RESTRICTED.get(a["category"], 0), f"{a['category']} needs a licence or extra review")
        add("reviewer_injection", 20 if a["injection"] else 0, "page contains instructions aimed at an AI reviewer")
    total = min(100, sum(p for _, p, _ in parts))
    sanctions_hit = "sanctions" not in missing and sig["sanctions_hit"]
    modelled = 5
    coverage = round((modelled - len(missing)) / modelled, 2)
    tier = "decline" if total >= DECLINE_FROM else "review" if total >= APPROVE_BELOW else "approve"
    reasons = []
    if sanctions_hit:
        tier, total = "decline", 100
        reasons.append("sanctions screen hit")
    if tier == "approve" and (missing & CRITICAL):
        tier = "review"
        reasons.append("a critical source is missing, so no automatic approval")
    elif tier == "approve" and coverage < MIN_COVERAGE:
        tier = "review"
        reasons.append(f"coverage {int(coverage * 100)}% is under {int(MIN_COVERAGE * 100)}%, so no automatic approval")
    return {"score": total, "tier": tier, "coverage": coverage, "contributions": [{"signal": n, "points": p, "why": w} for n, p, w in parts], "reasons": reasons}
