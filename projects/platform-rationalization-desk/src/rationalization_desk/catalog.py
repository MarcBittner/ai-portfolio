"""Synthetic enterprise platform portfolio and the leadership targets it is held to."""

AVAILABILITY_TARGET = 99.9
CFR_TARGET = 15.0
CURRENT_YEAR = 2026
MIGRATION_K_PER_LINK = 45
WEEKS_PER_LINK = 1.5

PLATFORMS = [
    {"id": "CRM-A", "name": "Donor CRM (main)", "group": "crm", "cost_k": 1900, "users": 640,
     "links": 14, "availability": 99.95, "cfr": 9.0, "debt": 2, "eol": 2031, "ai_changes_pct": 35},
    {"id": "CRM-B", "name": "Donor CRM (legacy regional)", "group": "crm", "cost_k": 620, "users": 90,
     "links": 5, "availability": 99.4, "cfr": 24.0, "debt": 5, "eol": 2027, "ai_changes_pct": 0},
    {"id": "ERP-1", "name": "Finance ERP", "group": "erp", "cost_k": 2400, "users": 210,
     "links": 11, "availability": 99.92, "cfr": 12.0, "debt": 3, "eol": 2030, "ai_changes_pct": 10},
    {"id": "HR-1", "name": "HR and payroll suite", "group": "hr", "cost_k": 780, "users": 1200,
     "links": 6, "availability": 99.93, "cfr": 8.0, "debt": 2, "eol": 2032, "ai_changes_pct": 5},
    {"id": "WEB-A", "name": "Public web CMS", "group": "web", "cost_k": 410, "users": 35,
     "links": 7, "availability": 99.85, "cfr": 18.0, "debt": 4, "eol": 2028, "ai_changes_pct": 40},
    {"id": "WEB-B", "name": "Campaign microsite builder", "group": "web", "cost_k": 230, "users": 12,
     "links": 3, "availability": 99.6, "cfr": 21.0, "debt": 4, "eol": 2027, "ai_changes_pct": 25},
    {"id": "DATA-1", "name": "Cloud data platform", "group": "data", "cost_k": 1350, "users": 160,
     "links": 18, "availability": 99.9, "cfr": 14.0, "debt": 2, "eol": 2033, "ai_changes_pct": 45},
    {"id": "IPAAS-1", "name": "Integration platform (iPaaS)", "group": "integration", "cost_k": 540,
     "users": 25, "links": 22, "availability": 99.97, "cfr": 11.0, "debt": 2, "eol": 2032,
     "ai_changes_pct": 30},
    {"id": "MW-OLD", "name": "On-premise middleware", "group": "integration", "cost_k": 450,
     "users": 8, "links": 9, "availability": 99.5, "cfr": 27.0, "debt": 5, "eol": 2026,
     "ai_changes_pct": 0},
]
BY_ID = {p["id"]: p for p in PLATFORMS}


def groups() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for p in PLATFORMS:
        out.setdefault(p["group"], []).append(p["id"])
    return out


def scorecard(p: dict) -> dict:
    breaches = []
    if p["availability"] < AVAILABILITY_TARGET:
        breaches.append(f"availability {p['availability']}% is under {AVAILABILITY_TARGET}%")
    if p["cfr"] > CFR_TARGET:
        breaches.append(f"change failure rate {p['cfr']}% is over {CFR_TARGET}%")
    if p["eol"] <= CURRENT_YEAR + 1:
        breaches.append(f"vendor support ends {p['eol']}")
    return {**p, "breaches": breaches, "meets_targets": not breaches}


def scorecards() -> list[dict]:
    return [scorecard(p) for p in PLATFORMS]


def ai_change_policy(p: dict) -> dict:
    """AI-written changes need a human approver; a platform that misses its targets needs two."""
    approvers = 1 if scorecard(p)["meets_targets"] else 2
    return {"id": p["id"], "ai_changes_pct": p["ai_changes_pct"], "approvers": approvers,
            "freeze": p["cfr"] > CFR_TARGET and p["ai_changes_pct"] > 20}
