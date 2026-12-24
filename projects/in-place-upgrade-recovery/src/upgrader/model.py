"""Stand-in for the real models: a fixed formula, so the same records always give the same score."""

import math
from datetime import date

AS_OF = date(2026, 1, 1)

WEIGHTS = {
    "2.7.4": {"encounter": 0.32, "lab": 0.55},
    "2.8.0": {"encounter": 0.22, "lab": 0.42, "note": 0.24, "imaging": 0.5},
}


def score(release: str, timeline: list[tuple[str, float, int]]) -> float:
    """timeline: (kind, value, age in days)"""
    weights = WEIGHTS[release]
    signal = sum(weights.get(kind, 0) * value * math.exp(-age / 365) for kind, value, age in timeline)
    return round(1 - math.exp(-signal), 3)
