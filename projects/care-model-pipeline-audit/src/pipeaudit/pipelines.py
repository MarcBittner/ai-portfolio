"""The legacy feature pipelines as they are found, and the one consolidated pipeline that replaces them."""

FEATURES = ("age", "weight_lb", "prior_hosp", "high_risk_meds", "missed_visits")


def _sql(weight: str, missed: str) -> str:
    return f"""SELECT e.episode_id, e.age, {weight} AS weight_lb, e.prior_hosp, e.high_risk_meds,
  (SELECT COUNT(*) FROM visits v WHERE v.episode_id = e.episode_id AND v.status IN ({missed})) AS missed_visits
FROM episodes e WHERE e.batch = :batch ORDER BY e.episode_id"""


LEGACY = {
    "training_notebook": {
        "title": "Training notebook",
        "runs": "When someone remembers",
        "feeds": "model training",
        "manual": "A person types 170 into blank weight cells before training. Not written down anywhere.",
        "doc": False,
        "sql": _sql("COALESCE(e.weight, 170)", "'missed'"),
    },
    "nightly_scoring": {
        "title": "Nightly scoring job",
        "runs": "Every night",
        "feeds": "clinician risk list",
        "manual": "",
        "doc": False,
        "sql": _sql("COALESCE(e.weight, 0)", "'missed', 'cancelled'"),
    },
    "dashboard_rollup": {
        "title": "Dashboard rollup",
        "runs": "Every hour",
        "feeds": "operations dashboard",
        "manual": "Restarted by hand when it times out.",
        "doc": False,
        "sql": _sql("COALESCE(e.weight, 0)", "'missed', 'cancelled'"),
    },
    "weight_export": {
        "title": "Weight export",
        "runs": "Every night",
        "feeds": "",
        "manual": "",
        "doc": False,
        "sql": "SELECT e.episode_id, e.weight AS weight_lb FROM episodes e WHERE e.batch = :batch ORDER BY e.episode_id",
    },
}

CHOICES = {
    "missed_visits": {
        "question": "Does a visit the agency cancelled count as missed by the patient?",
        "options": {"missed_only": "No, count only missed", "with_cancelled": "Yes, count both"},
    },
    "weight_lb": {
        "question": "What goes into a blank weight?",
        "options": {"median": "The median weight of the training rows", "zero": "Zero"},
    },
}


def consolidated_sql(rules: dict, median: float) -> str:
    missed = ["'missed'"] + (["'cancelled'"] if rules.get("missed_visits") == "with_cancelled" else [])
    missed += [f"'{s}'" for s in rules.get("status_as_missed", [])]
    weight = "e.weight"
    for r in rules.get("kg_sources", []):
        when = f"e.source = '{r['source']}' AND e.episode_id >= {int(r['from_episode'])}"
        weight = f"CASE WHEN {when} THEN ROUND({weight} / 0.4536) ELSE {weight} END"
    blank = 0 if rules.get("weight_lb") == "zero" else median
    return _sql(f"COALESCE({weight}, {blank})", ", ".join(missed))
