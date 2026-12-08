"""Pilot evidence: baseline, comparison cohort, counter-metrics, and an honest claim level. Data is synthetic."""
from __future__ import annotations

from math import fsum
from statistics import median

# (metric, unit, better direction, guardrail %, pilot before, pilot after, comparison before, comparison after); one value per week
METRICS = [
    ("Lead time, ticket to production", "days", "down", None,
     [6.1, 5.8, 6.4, 6.0, 5.9, 6.2], [4.6, 4.1, 3.9, 3.8, 3.6, 3.7], [6.0, 6.3, 5.9, 6.1, 6.2, 6.0], [5.8, 5.9, 5.6, 5.7, 5.8, 5.6]),
    ("Review wait", "hours", "down", None,
     [9, 10, 9, 11, 10, 9], [14, 16, 17, 18, 17, 19], [10, 9, 10, 10, 11, 10], [10, 11, 10, 10, 9, 10]),
    ("Change failure rate", "%", "down", 10,
     [11, 12, 10, 11, 12, 11], [11, 12, 12, 11, 12, 11], [12, 11, 11, 12, 11, 12], [11, 12, 11, 12, 11, 12]),
    ("Rework within 14 days", "% of changes", "down", 10,
     [8, 9, 8, 8, 9, 8], [11, 12, 13, 12, 12, 13], [9, 8, 9, 8, 9, 9], [9, 9, 8, 9, 8, 9]),
    ("Model cost per merged change", "USD", "down", None,
     [0, 0, 0, 0, 0, 0], [3.2, 3.0, 2.9, 3.1, 2.8, 2.7], [0, 0, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0]),
]
SELF_SELECTED = True


def _did(pb, pa, cb, ca) -> float:
    return (median(pa) - median(pb)) - (median(ca) - median(cb))


def report(self_selected: bool = SELF_SELECTED) -> dict:
    rows, breaches = [], []
    for name, unit, better, guard, pb, pa, cb, ca in METRICS:
        base, effect = median(pb), _did(pb, pa, cb, ca)
        pct = round(100 * effect / base, 1) if base else None
        worse = effect > 0 if better == "down" else effect < 0
        if guard is not None and pct is not None and worse and abs(pct) > guard:
            breaches.append(name)
        # noise floor: the largest week-to-week swing inside the pilot baseline
        noise = max(pb) - min(pb)
        level = "no clear change" if abs(effect) <= noise else ("correlation" if self_selected else "estimated effect")
        rows.append({"metric": name, "unit": unit, "pilot_before": round(base, 2), "pilot_after": round(median(pa), 2), "comparison_before": round(median(cb), 2),
                     "comparison_after": round(median(ca), 2), "difference_in_differences": round(fsum([effect]), 2), "pct_of_baseline": pct,
                     "claim": level if base else "measured cost", "worse": worse and abs(effect) > noise})
    verdict = ("HOLD: do not scale yet. Counter-metric breached: " + ", ".join(breaches)) if breaches else "SCALE to the next cohort"
    return {"rows": rows, "verdict": verdict, "breaches": breaches,
            "caveat": ("The pilot teams volunteered, so these are correlations. A causal claim needs assignment the teams do not choose "
                       "(for example a staggered rollout in random order)." if self_selected else
                       "Teams were assigned in random order, so the difference-in-differences is an estimated effect.")}


STAGES = {"specify": 60, "implement": 50, "review": 56, "test and CI": 70, "release": 80}


def flow(speedup: float = 2.0, review_help: float = 1.0, demand: float = 100.0) -> dict:
    cap = {k: float(v) for k, v in STAGES.items()}
    cap["implement"] *= speedup
    cap["review"] *= review_help
    inflow, out = demand, []
    for stage, c in cap.items():
        done = min(inflow, c)
        out.append({"stage": stage, "capacity": round(c, 1), "arrives": round(inflow, 1), "queued_per_week": round(inflow - done, 1)})
        inflow = done
    before = min(demand, min(STAGES.values()))
    limit = min(cap, key=cap.get)
    return {"stages": out, "delivered_per_week": round(inflow, 1), "delivered_before": before, "constraint": limit}
