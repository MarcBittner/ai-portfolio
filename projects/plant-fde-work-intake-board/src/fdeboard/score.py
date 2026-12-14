from __future__ import annotations

from .data import STRATEGIC

RATE = 85
W = {"impact": 0.5, "feasibility": 0.3, "alignment": 0.2}
IMPACT_CAP_HOURS = 15


def feasibility(f: dict) -> tuple[float, list[str]]:
    v, why = 0.4, ["base 0.40"]
    if f["data_source_digital"]:
        v += 0.3
        why.append("+0.30 the data already exists in a digital system")
    else:
        why.append("+0.00 the data is on paper or in heads")
    if 0 < len(f["systems"]) <= 2:
        v += 0.15
        why.append("+0.15 touches at most two systems")
    if f["scope"] == "whole-plant":
        v -= 0.3
        why.append("-0.30 whole-plant scope")
    if f["hours_per_week"] is None:
        v -= 0.1
        why.append("-0.10 loss not quantified")
    return round(max(0.05, min(1.0, v)), 2), why


def score(f: dict) -> dict:
    hrs = f["hours_per_week"] or 0.0
    impact = round(min(hrs / IMPACT_CAP_HOURS, 1.0), 2)
    feas, why = feasibility(f)
    align = STRATEGIC.get(f["loss"], 0.0)
    pr = round(100 * (W["impact"] * impact + W["feasibility"] * feas + W["alignment"] * align), 1)
    return {
        "priority": pr,
        "impact": impact,
        "feasibility": feas,
        "alignment": align,
        "annual_value_k": round(hrs * RATE * 52 / 1000, 1),
        "feasibility_why": why,
    }
