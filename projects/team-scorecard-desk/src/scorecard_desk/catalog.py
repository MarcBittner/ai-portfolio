"""Synthetic service catalog for one team, and Scorecard rules evaluated by code."""

SERVICES = [
    {"id": "billing-api", "tier": 1, "owner": "Rosa", "runbook": True, "slo": True, "coverage": 81,
     "oldest_cve_days": 4, "alerts_tested": True, "timeouts": True, "pages_90d": 9, "night_pages_90d": 3},
    {"id": "invoice-worker", "tier": 1, "owner": "Kofi", "runbook": True, "slo": False, "coverage": 64,
     "oldest_cve_days": 41, "alerts_tested": False, "timeouts": True, "pages_90d": 22, "night_pages_90d": 11},
    {"id": "webhook-relay", "tier": 1, "owner": None, "runbook": False, "slo": False, "coverage": 38,
     "oldest_cve_days": 75, "alerts_tested": False, "timeouts": False, "pages_90d": 31, "night_pages_90d": 17},
    {"id": "plans-service", "tier": 2, "owner": "Mei", "runbook": True, "slo": True, "coverage": 77,
     "oldest_cve_days": 12, "alerts_tested": True, "timeouts": True, "pages_90d": 3, "night_pages_90d": 0},
    {"id": "usage-meter", "tier": 2, "owner": "Ivan", "runbook": True, "slo": True, "coverage": 72,
     "oldest_cve_days": 18, "alerts_tested": False, "timeouts": True, "pages_90d": 7, "night_pages_90d": 2},
    {"id": "export-jobs", "tier": 3, "owner": "Mei", "runbook": False, "slo": False, "coverage": 55,
     "oldest_cve_days": 20, "alerts_tested": False, "timeouts": True, "pages_90d": 2, "night_pages_90d": 0},
]

LEVELS = ["Bronze", "Silver", "Gold"]
RULES = [
    ("owner", "Bronze", "has a named owner", lambda s: s["owner"] is not None),
    ("runbook", "Bronze", "has a runbook", lambda s: s["runbook"]),
    ("cve", "Bronze", "no dependency CVE older than 30 days", lambda s: s["oldest_cve_days"] <= 30),
    ("slo", "Silver", "has an SLO", lambda s: s["slo"]),
    ("coverage", "Silver", "test coverage at least 70%", lambda s: s["coverage"] >= 70),
    ("timeouts", "Silver", "outbound calls have timeouts", lambda s: s["timeouts"]),
    ("alerts", "Gold", "alerts tested this quarter", lambda s: s["alerts_tested"]),
    ("quiet", "Gold", "fewer than 5 pages in 90 days", lambda s: s["pages_90d"] < 5),
]


def score(service: dict, fixed: frozenset | set = frozenset()) -> dict:
    """`fixed` names rules a planned item will repair."""
    failed = [
        {"rule": r, "level": lv, "text": t}
        for r, lv, t, ok in RULES
        if r not in fixed and not ok(service)
    ]
    level = "None"
    for lv in LEVELS:
        if any(f["level"] == lv for f in failed):
            break
        level = lv
    return {**service, "level": level, "failed": failed}


def scorecards(fixed: dict[str, set[str]] | None = None) -> list[dict]:
    return [score(s, (fixed or {}).get(s["id"], set())) for s in SERVICES]


def silver_or_better(cards: list[dict]) -> int:
    return sum(c["level"] in ("Silver", "Gold") for c in cards)
