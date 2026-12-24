"""A small plan whose schedule and bill can be worked out on paper.

Week 0 starts Monday 4 January 2027. Every finished move took exactly its planned time,
so each run is the same and every expected figure in the tests is an exact number.
"""
from copy import deepcopy

from exitdesk.model import Plan

BASE = {
    "as_of": "2027-01-04",
    "hosting": {
        "notice_due": "2027-01-29", "term_end": "2027-01-31", "monthly_fee": 100_000,
        "renewal_months": 12, "renewal_uplift_pct": 5, "extension_months": 3, "extension_premium_pct": 20,
        "holdover_pct": 150, "holdover_max_months": 2,
    },
    "aws": {"baseline_monthly": 0, "spent_to_date": 0, "build_share_pct": 50,
            "years": [{"end": "2027-12-31", "commitment": 0}]},
    "team": {"cloud": {"us": 1, "india": 0}, "devops": {"us": 0, "india": 0}, "systems": {"us": 0, "india": 0}},
    "contractors": {"lead_weeks": 2, "us_weekly": 5000, "india_weekly": 2000},
    "work": [],
    "environments": [{"name": "A", "weeks": 4, "cloud": 1, "bake_weeks": 2}],
    "finished": [{"name": f"F{i}", "planned": 10, "actual": 10} for i in range(5)],
    "dark_tolerance_pct": 5,
}


def plan(**changes) -> Plan:
    raw = deepcopy(BASE)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(raw.get(key), dict):
            raw[key].update(value)
        else:
            raw[key] = value
    return Plan.model_validate(raw)


def env(name, weeks, **more):
    return {"name": name, "weeks": weeks, "cloud": 1, "bake_weeks": 2, **more}
