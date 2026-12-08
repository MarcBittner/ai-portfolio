"""Simulated post-deploy drill: a seeded error series judged by multi-window SLO burn rate."""

from __future__ import annotations

import random

SLO = 0.999
# Page-level thresholds from the Google SRE workbook: 14.4x burn over both a long and a short window.
THRESHOLD = 14.4
SHORT, LONG, MINUTES = 5, 30, 45


def series(kind: str) -> list[float]:
    rng = random.Random(kind)
    out = []
    for minute in range(MINUTES):
        rate = rng.uniform(0.0002, 0.0009)
        if kind == "regression" and minute >= 8:
            rate = rng.uniform(0.025, 0.04)
        out.append(rate)
    return out


def run(kind: str) -> dict:
    rates, budget = series(kind), 1 - SLO
    tripped = None
    for minute in range(LONG, MINUTES + 1):
        short = sum(rates[minute - SHORT:minute]) / SHORT / budget
        long = sum(rates[minute - LONG:minute]) / LONG / budget
        if short > THRESHOLD and long > THRESHOLD:
            tripped = minute
            break
    peak = max(sum(rates[m - SHORT:m]) / SHORT / budget for m in range(SHORT, MINUTES + 1))
    return {"passed": tripped is None, "tripped_at_minute": tripped, "peak_burn_rate": round(peak, 1),
            "threshold": THRESHOLD, "error_rate": [round(r, 5) for r in rates]}
