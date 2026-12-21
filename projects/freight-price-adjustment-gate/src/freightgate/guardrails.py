"""Verification guardrails applied to every price adjustment, whoever proposed it."""
from __future__ import annotations

from dataclasses import dataclass

MARGIN_FLOOR = 0.05
MAX_MOVE = 0.12
MAX_PEAK_CUT = 0.03
MIN_SUPPORT = 40


@dataclass(frozen=True)
class Adjustment:
    id: str
    source: str
    title: str
    lane: str | None
    peak_only: bool
    delta: float
    rationale: str


def check(adj: Adjustment, sample: list[dict]) -> list[dict]:
    """Return one result per rule. `sample` holds model-priced quotes the adjustment would touch."""
    touched = [s for s in sample if (adj.lane is None or s["lane"] == adj.lane)
               and (not adj.peak_only or s["peak"])]
    worst = min((((s["base"] * (1 + adj.delta)) - s["cost"]) / (s["base"] * (1 + adj.delta))
                 for s in touched), default=1.0)
    mean = (sum(((s["base"] * (1 + adj.delta)) - s["cost"]) / (s["base"] * (1 + adj.delta))
                for s in touched) / len(touched)) if touched else 0.0
    return [
        {"rule": "bounded move", "ok": abs(adj.delta) <= MAX_MOVE,
         "detail": f"{adj.delta:+.1%} against a +/-{MAX_MOVE:.0%} limit"},
        {"rule": "margin floor", "ok": mean >= MARGIN_FLOOR,
         "detail": f"mean margin after change {mean:.1%} against a {MARGIN_FLOOR:.0%} floor "
                   f"(worst quote {worst:.1%})"},
        {"rule": "peak protection", "ok": not (adj.peak_only and adj.delta < -MAX_PEAK_CUT),
         "detail": f"peak-season cuts capped at {MAX_PEAK_CUT:.0%}"},
        {"rule": "enough evidence", "ok": len(touched) >= MIN_SUPPORT,
         "detail": f"{len(touched)} quotes in the replay sample, {MIN_SUPPORT} needed"},
    ]
