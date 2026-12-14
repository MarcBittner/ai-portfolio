"""Synthetic program-organisation portfolio: prototypes built by program teams and the datasets behind them."""

SUPPORT_HOURS_WEEK = 12
MAX_STALE_DAYS = 7
MIN_COMPLETENESS = 95

PROTOTYPES = [
    {"id": "P1", "name": "Grant-report builder", "built_by": "program staff", "users": 140,
     "hours_saved_week": 60, "support_hours_week": 6, "owner": True, "runbook": True,
     "monitoring": True, "sensitive": False, "security_review": False, "data": ["D1", "D2"]},
    {"id": "P2", "name": "Participant intake form", "built_by": "program staff", "users": 320,
     "hours_saved_week": 85, "support_hours_week": 10, "owner": True, "runbook": False,
     "monitoring": True, "sensitive": True, "security_review": False, "data": ["D3"]},
    {"id": "P3", "name": "Proposal drafting assistant", "built_by": "business development",
     "users": 45, "hours_saved_week": 40, "support_hours_week": 5, "owner": False, "runbook": False,
     "monitoring": False, "sensitive": False, "security_review": False, "data": ["D5"]},
    {"id": "P4", "name": "Timesheet reminder bot", "built_by": "operations", "users": 900,
     "hours_saved_week": 30, "support_hours_week": 3, "owner": True, "runbook": True,
     "monitoring": True, "sensitive": False, "security_review": True, "data": ["D6"]},
    {"id": "P5", "name": "Survey data cleaner", "built_by": "research team", "users": 60,
     "hours_saved_week": 55, "support_hours_week": 8, "owner": True, "runbook": True,
     "monitoring": False, "sensitive": True, "security_review": True, "data": ["D3", "D4"]},
    {"id": "P6", "name": "Partner dashboard", "built_by": "program staff", "users": 75,
     "hours_saved_week": 25, "support_hours_week": 7, "owner": False, "runbook": True,
     "monitoring": True, "sensitive": False, "security_review": False, "data": ["D1", "D4"]},
    {"id": "P7", "name": "Learner outcomes explorer", "built_by": "research team", "users": 210,
     "hours_saved_week": 70, "support_hours_week": 12, "owner": True, "runbook": True,
     "monitoring": True, "sensitive": True, "security_review": True, "data": ["D3", "D4"]},
]

DATASETS = [
    {"id": "D1", "name": "Program budgets and spend", "system": "ERP", "steward": "Finance",
     "stale_days": 1, "completeness": 99, "conflicting_definition": None},
    {"id": "D2", "name": "Grant awards", "system": "Grants system", "steward": "Finance",
     "stale_days": 3, "completeness": 97, "conflicting_definition": None},
    {"id": "D3", "name": "Participants", "system": "Intake forms", "steward": "Programs",
     "stale_days": 2, "completeness": 96, "conflicting_definition": "CRM counts a participant on "
     "enrolment, intake forms count on first session"},
    {"id": "D4", "name": "Learner outcomes", "system": "Survey tools", "steward": None,
     "stale_days": 30, "completeness": 88, "conflicting_definition": None},
    {"id": "D5", "name": "Proposals pipeline", "system": "CRM", "steward": "Business development",
     "stale_days": 5, "completeness": 93, "conflicting_definition": None},
    {"id": "D6", "name": "Staff time", "system": "HR suite", "steward": "People",
     "stale_days": 1, "completeness": 100, "conflicting_definition": None},
    {"id": "D7", "name": "Partner organisations", "system": "CRM", "steward": "Programs",
     "stale_days": 4, "completeness": 98, "conflicting_definition": None},
]
DS_BY_ID = {d["id"]: d for d in DATASETS}
PR_BY_ID = {p["id"]: p for p in PROTOTYPES}


def dataset_card(d: dict) -> dict:
    gaps = []
    if not d["steward"]:
        gaps.append("no named data steward")
    if d["stale_days"] > MAX_STALE_DAYS:
        gaps.append(f"last refreshed {d['stale_days']} days ago (limit {MAX_STALE_DAYS})")
    if d["completeness"] < MIN_COMPLETENESS:
        gaps.append(f"{d['completeness']}% complete (floor {MIN_COMPLETENESS}%)")
    if d["conflicting_definition"]:
        gaps.append("two systems define it differently: " + d["conflicting_definition"])
    return {**d, "gaps": gaps, "certified": not gaps}


def dataset_cards() -> list[dict]:
    return [dataset_card(d) for d in DATASETS]


def prototype_card(p: dict) -> dict:
    missing = []
    if not p["owner"]:
        missing.append("no named service owner")
    if not p["runbook"]:
        missing.append("no runbook")
    if not p["monitoring"]:
        missing.append("no monitoring")
    if p["sensitive"] and not p["security_review"]:
        missing.append("handles sensitive data without a security review")
    blockers = [f"reads {d} ({DS_BY_ID[d]['name']}), which is not certified"
                for d in p["data"] if not dataset_card(DS_BY_ID[d])["certified"]]
    status = "ready" if not missing and not blockers else \
        ("conditional" if not missing else "not ready")
    return {**p, "missing": missing, "data_blockers": blockers, "status": status}


def prototype_cards() -> list[dict]:
    return [prototype_card(p) for p in PROTOTYPES]
