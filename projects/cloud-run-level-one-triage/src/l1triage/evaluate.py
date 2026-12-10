"""Replays every incident class with fresh traffic and compares the verdict with the known cause."""

from __future__ import annotations

from functools import lru_cache

from .sim import SCENARIOS
from .triage import triage

SEEDS = (1, 2, 3)


@lru_cache(maxsize=1)
def run() -> dict:
    rows = []
    for key, sc in SCENARIOS.items():
        results = [triage(key, seed)["verdict"] for seed in SEEDS]
        rows.append({"incident": sc.title, "expected": sc.truth, "correct": sum(v == sc.truth for v in results), "runs": len(SEEDS)})
    return {"rows": rows, "correct": sum(r["correct"] for r in rows), "runs": sum(r["runs"] for r in rows)}
