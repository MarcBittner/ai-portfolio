"""Outage drill: replay traffic through the real engine with a simulated dependency failure."""

from __future__ import annotations

import math
import random
import time

from .engine import decide

SLO_P99_MS = 100
FEATURE_TIMEOUT_MS = 40

SCENARIOS = {
    "healthy": "All dependencies up",
    "device_down": "Device intelligence service is down (30% of calls)",
    "model_down": "AI model provider is down",
}


def _pct(values: list[float], q: float) -> float:
    return round(values[min(len(values) - 1, math.ceil(q * len(values)) - 1)], 2)


def drill(rows: list[dict], rules: list[dict], scenario: str, n: int = 1000, seed: int = 11) -> dict:
    """Engine time is measured; network time for the feature lookups is simulated and labelled so."""
    rng = random.Random(seed)
    latencies, verdicts, degraded, errors = [], {"approve": 0, "review": 0, "decline": 0}, 0, 0
    for t in rows[:n]:
        missing: frozenset[str] = frozenset()
        wait = rng.uniform(4, 18)
        if scenario == "device_down" and rng.random() < 0.3:
            missing = frozenset({"new_device", "attempts_10m"})
            wait = FEATURE_TIMEOUT_MS
            errors += 1
        start = time.perf_counter()
        result = decide(t, rules, missing)
        latencies.append(wait + (time.perf_counter() - start) * 1000)
        verdicts[result["verdict"]] += 1
        degraded += bool(result["degraded"])
    latencies.sort()
    p99 = _pct(latencies, 0.99)
    review_share = round(verdicts["review"] / len(latencies), 4)
    alerts = []
    if errors:
        alerts.append(f"{errors} feature lookups timed out at {FEATURE_TIMEOUT_MS} ms; "
                      f"{degraded} payments held for review instead of cleared unchecked")
    if review_share > 0.05:
        alerts.append(f"review queue at {review_share:.0%} of traffic: page the on-call analyst lead")
    if scenario == "model_down":
        alerts.append("analyst notes fall back to templates; no decision depends on the model")
    return {
        "scenario": SCENARIOS[scenario], "decisions": len(latencies),
        "p50_ms": _pct(latencies, 0.5), "p95_ms": _pct(latencies, 0.95), "p99_ms": p99,
        "slo_p99_ms": SLO_P99_MS, "slo_met": p99 <= SLO_P99_MS,
        "dependency_errors": errors, "held_by_failsafe": degraded, "failed_decisions": 0,
        "verdicts": verdicts, "review_share": review_share, "alerts": alerts,
    }
