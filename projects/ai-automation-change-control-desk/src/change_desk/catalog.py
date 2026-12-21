"""Synthetic portfolio of AI and automation solutions waiting for production release in a regulated enterprise."""

CHANGE_SLOTS = 3
SUPPORT_HOURS_WEEK = 14
MIN_COVERAGE = 80
MIN_EVAL = 0.90

APPROVALS = {
    "api": "IT and Enterprise AI: API access and integration design",
    "architecture": "Architecture review",
    "security": "Security review",
    "privacy": "Privacy review (personal or patient data)",
    "quality": "Quality review (regulated workflow)",
    "change": "Change-control ticket",
}

SOLUTIONS = [
    {"id": "S1", "name": "Order-to-ERP sync service", "kind": "integration", "owner_team": "Finance operations",
     "users": 180, "hours_saved_week": 45, "support_hours_week": 4, "personal_data": False,
     "regulated": False, "approved": ["api", "architecture", "security", "change"],
     "tests_passing": True, "coverage": 91, "eval_score": None, "human_oversight": None,
     "monitoring": True, "runbook": True, "rollback": True},
    {"id": "S2", "name": "Clinical-document intake (document intelligence)", "kind": "ai",
     "owner_team": "Revenue cycle", "users": 320, "hours_saved_week": 110, "support_hours_week": 8,
     "personal_data": True, "regulated": True, "approved": ["api", "architecture", "security", "privacy"],
     "tests_passing": True, "coverage": 86, "eval_score": 0.93, "human_oversight": True,
     "monitoring": True, "runbook": True, "rollback": True},
    {"id": "S3", "name": "Policy question assistant (retrieval-augmented)", "kind": "ai",
     "owner_team": "Quality and regulatory", "users": 600, "hours_saved_week": 70, "support_hours_week": 6,
     "personal_data": False, "regulated": True,
     "approved": ["api", "architecture", "security", "quality", "change"],
     "tests_passing": True, "coverage": 84, "eval_score": 0.87, "human_oversight": True,
     "monitoring": True, "runbook": True, "rollback": True},
    {"id": "S4", "name": "Service-ticket triage agent", "kind": "ai", "owner_team": "Customer support",
     "users": 95, "hours_saved_week": 55, "support_hours_week": 5, "personal_data": False,
     "regulated": False, "approved": ["api", "architecture", "security", "change"],
     "tests_passing": True, "coverage": 88, "eval_score": 0.95, "human_oversight": True,
     "monitoring": True, "runbook": True, "rollback": True},
    {"id": "S5", "name": "Supplier-invoice matching workflow", "kind": "automation",
     "owner_team": "Procurement", "users": 40, "hours_saved_week": 35, "support_hours_week": 3,
     "personal_data": False, "regulated": False, "approved": ["api", "architecture", "security", "change"],
     "tests_passing": False, "coverage": 72, "eval_score": None, "human_oversight": None,
     "monitoring": True, "runbook": False, "rollback": True},
    {"id": "S6", "name": "Lab-order routing automation", "kind": "automation", "owner_team": "Laboratory operations",
     "users": 75, "hours_saved_week": 50, "support_hours_week": 6, "personal_data": True,
     "regulated": True, "approved": ["api", "architecture"],
     "tests_passing": True, "coverage": 90, "eval_score": None, "human_oversight": None,
     "monitoring": False, "runbook": True, "rollback": False},
]
BY_ID = {s["id"]: s for s in SOLUTIONS}

LIVE = [
    {"name": "Contract clause finder", "adopted_pct": 78, "cycle_days_before": 9.0, "cycle_days_after": 3.5,
     "error_rate_pct": 2.1, "uptime_pct": 99.7, "eval_score": 0.94, "eval_floor": MIN_EVAL},
    {"name": "Expense-report classifier", "adopted_pct": 41, "cycle_days_before": 6.0, "cycle_days_after": 5.2,
     "error_rate_pct": 6.8, "uptime_pct": 99.1, "eval_score": 0.88, "eval_floor": MIN_EVAL},
    {"name": "Shipment-exception notifier", "adopted_pct": 92, "cycle_days_before": 2.0, "cycle_days_after": 0.4,
     "error_rate_pct": 0.9, "uptime_pct": 99.9, "eval_score": None, "eval_floor": None},
]


def live_cards() -> list[dict]:
    out = []
    for item in LIVE:
        flags = []
        if item["eval_score"] is not None and item["eval_score"] < item["eval_floor"]:
            flags.append(f"evaluation score {item['eval_score']:.2f} fell below the {item['eval_floor']:.2f} floor")
        if item["uptime_pct"] < 99.5:
            flags.append(f"uptime {item['uptime_pct']}% is under 99.5%")
        if item["adopted_pct"] < 50:
            flags.append(f"only {item['adopted_pct']}% of eligible users have adopted it")
        out.append({**item, "flags": flags, "action": "review and fix before expanding" if flags else "keep running"})
    return out


def card(s: dict) -> dict:
    missing = []
    for key, label in APPROVALS.items():
        if key == "privacy" and not s["personal_data"]:
            continue
        if key == "quality" and not s["regulated"]:
            continue
        if key not in s["approved"]:
            missing.append(f"waiting on: {label}")
    if not s["tests_passing"]:
        missing.append("automated tests are failing")
    if s["coverage"] < MIN_COVERAGE:
        missing.append(f"test coverage {s['coverage']}% (floor {MIN_COVERAGE}%)")
    if s["kind"] == "ai":
        if s["eval_score"] is None or s["eval_score"] < MIN_EVAL:
            missing.append(f"evaluation score {s['eval_score']} (floor {MIN_EVAL})")
        if not s["human_oversight"]:
            missing.append("no human oversight step")
    if not s["monitoring"]:
        missing.append("no monitoring or alerts")
    if not s["runbook"]:
        missing.append("no runbook for support")
    if not s["rollback"]:
        missing.append("no deployment plan with rollback")
    waiting = [m for m in missing if m.startswith("waiting on")]
    status = "ready" if not missing else ("approvals pending" if len(waiting) == len(missing) else "not ready")
    return {**s, "missing": missing, "status": status}


def solution_cards() -> list[dict]:
    return [card(s) for s in SOLUTIONS]
