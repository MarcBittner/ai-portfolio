"""Four fictional months of one dedicated environment, as raw measurements."""

from __future__ import annotations

PROBE_REGIONS = ("us-east", "us-west", "eu-west")
MONTH_MIN = 30 * 24 * 60

COMMITMENTS = {
    "availability_pct": 99.9,
    "rto_min": 60,
    "rpo_min": 15,
    "restore_test_max_age_days": 31,
    "freshness_min": 30,
    "latency_p95_ms": {"work order read": 400, "build record write": 800, "part search": 1200, "bulk export": 30000},
}

# Typical (p50, p95, p99) in a healthy month.
HEALTHY = {
    "work order read": (90, 260, 520),
    "build record write": (180, 520, 900),
    "part search": (310, 840, 1600),
    "bulk export": (8000, 19000, 27000),
}


def _outage(day, minutes, failing, what, planned=False):
    return {"day": day, "minutes": minutes, "failing_probes": list(failing), "what": what, "announced_maintenance": planned}


ALL = PROBE_REGIONS

MONTHS = [
    {
        "id": "clean",
        "title": "A quiet month",
        "story": "One announced upgrade and one network blip seen from a single probe.",
        "events": [
            _outage(6, 40, ALL, "Announced database minor-version upgrade", planned=True),
            _outage(17, 12, ["eu-west"], "One probe lost its network path"),
        ],
        "latency": dict(HEALTHY),
        "restore": {"age_days": 9, "last_recoverable_min_before": 4, "restore_took_min": 38, "data_checked": True},
        "pipeline_worst_lag_min": 18,
    },
    {
        "id": "failover",
        "title": "An availability zone failed",
        "story": "The database failed over to the second zone. Customers saw errors for a while.",
        "events": [
            _outage(11, 26, ALL, "Zone failure, database promoted in the second zone"),
            _outage(11, 7, ["us-east", "us-west"], "Connection pool did not reconnect after promotion"),
        ],
        "latency": {**HEALTHY, "build record write": (210, 690, 1500)},
        "restore": {"age_days": 21, "last_recoverable_min_before": 6, "restore_took_min": 47, "data_checked": True},
        "pipeline_worst_lag_min": 27,
    },
    {
        "id": "slow-search",
        "title": "Search got slow and the pipeline fell behind",
        "story": "A large parts import left the search query scanning a whole table. No outage at all.",
        "events": [],
        "latency": {**HEALTHY, "part search": (640, 3900, 7200), "bulk export": (11000, 28500, 41000)},
        "restore": {"age_days": 14, "last_recoverable_min_before": 5, "restore_took_min": 42, "data_checked": True},
        "pipeline_worst_lag_min": 95,
    },
    {
        "id": "untested",
        "title": "Perfect uptime, recovery never proven",
        "story": "Nothing broke. The last restore test is old and nobody checked the restored data.",
        "events": [],
        "latency": dict(HEALTHY),
        "restore": {"age_days": 74, "last_recoverable_min_before": 5, "restore_took_min": 33, "data_checked": False},
        "pipeline_worst_lag_min": 12,
    },
]

BY_ID = {m["id"]: m for m in MONTHS}
