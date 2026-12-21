"""Alert rules are data, versioned with the feeds; the evaluator is the only code."""

from __future__ import annotations

RULES = [
    {"id": "volume-drop", "description": "Row count falls more than 50% below the smoothed (EWMA, alpha 0.3) volume of earlier loads", "severity": "page"},
    {"id": "contract-bad-rate", "description": "More than 2% of rows are quarantined", "severity": "page", "threshold": 0.02},
    {"id": "model-tests", "description": "Any SQL model test fails", "severity": "ticket"},
    {"id": "slow-run", "description": "A run takes longer than 5 seconds", "severity": "ticket", "threshold": 5.0},
]


def ewma(values: list[float], alpha: float = 0.3) -> float:
    s = values[0]
    for v in values[1:]:
        s = alpha * v + (1 - alpha) * s
    return s


def evaluate(feed: str, metrics: dict, history: list[int]) -> list[dict]:
    fired = []
    base = ewma(history)
    if metrics["rows"] is not None and metrics["rows"] < base * 0.5:
        fired.append({"rule": "volume-drop", "severity": "page", "message": f"{feed}: {metrics['rows']} rows against an expected {base:.0f}"})
    if metrics["bad_rate"] is not None and metrics["bad_rate"] > RULES[1]["threshold"]:
        fired.append({"rule": "contract-bad-rate", "severity": "page", "message": f"{feed}: {metrics['bad_rate']:.0%} of rows quarantined"})
    if metrics["tests_failed"]:
        fired.append({"rule": "model-tests", "severity": "ticket", "message": f"{feed}: {metrics['tests_failed']} model test(s) failed"})
    if metrics.get("seconds", 0) > RULES[3]["threshold"]:
        fired.append({"rule": "slow-run", "severity": "ticket", "message": f"{feed}: run took {metrics['seconds']}s"})
    return fired
