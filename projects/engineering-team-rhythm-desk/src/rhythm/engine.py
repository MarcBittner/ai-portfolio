"""Pure functions: current state and agreed changes, one-on-ones, and plan trust."""

from __future__ import annotations

import math
import statistics
from datetime import date

from rhythm.data import AS_OF, CADENCE_DAYS, MAX_ACTIVE_CHANGES


def _d(s: str) -> date:
    return date.fromisoformat(s)


def priorities(team: dict, signed: dict[str, list[str]]) -> dict:
    """A change is agreed only when the CTO and the lead of its area have both signed."""
    leads = team["leads"]
    rows, agreed = [], 0
    for pr in team["priorities"]:
        have = set(signed.get(pr["id"], pr["signed"]))
        need = ["CTO", leads[pr["area"]]]
        missing = [n for n in need if n not in have]
        status = "agreed" if not missing else "needs sign-off"
        notes = []
        if status == "agreed":
            agreed += 1
        if not any(p["area"] == pr["area"] and p["verdict"] == "change" for p in team["practices"]):
            notes.append("This area's observed practices are all worth keeping, so nothing recorded backs the change.")
        rows.append({**pr, "need": need, "have": sorted(have), "missing": missing, "status": status, "notes": notes})
    over = max(0, agreed - MAX_ACTIVE_CHANGES)
    unknown = [p for p in team["practices"] if p["verdict"] == "unknown"]
    verdict = "ready" if not over and not unknown else "hold"
    headline = f"{agreed} of {len(rows)} changes agreed by the CTO and the area lead."
    if over:
        headline += f" Only {MAX_ACTIVE_CHANGES} at a time: start with the first {MAX_ACTIVE_CHANGES}, queue {over}."
    if unknown:
        headline += f" Learn first: {unknown[0]['name'].lower()} is not understood yet."
    return {"rows": rows, "agreed": agreed, "limit": MAX_ACTIVE_CHANGES, "over": over, "verdict": verdict, "headline": headline, "practices": team["practices"]}


def one_on_ones(team: dict, held: dict[str, str]) -> dict:
    rows, overdue, no_exp = [], 0, 0
    for name, area, last, has_exp in team["members"]:
        last = held.get(name, last)
        days = (AS_OF - _d(last)).days
        is_over = days > CADENCE_DAYS
        lead = team["leads"][area] == name
        overdue += is_over
        no_exp += (not has_exp)
        rows.append({"name": name, "area": area, "lead": lead, "last": last, "days": days, "overdue": is_over, "expectations": has_exp})
    covered = len(rows) - overdue
    pct = round(100 * covered / len(rows))
    return {"rows": rows, "overdue": overdue, "no_expectations": no_exp, "covered_pct": pct, "cadence": CADENCE_DAYS,
            "headline": f"{covered} of {len(rows)} people had a one-on-one in the last {CADENCE_DAYS} days; {no_exp} have no written expectations."}


def plan(team: dict) -> dict:
    cycles = team["cycles"]
    ratios = [d / c for c, d in cycles]
    recent = ratios[-4:]
    median = statistics.median(ratios)
    capacity, planned = team["capacity"], team["planned_cycle"]
    safe = math.floor(capacity * median)
    dates = [_d(x) for x in team["planning_dates"]]
    gaps = [(b - a).days for a, b in zip(dates, dates[1:], strict=False)]
    steady = (max(gaps) - min(gaps)) <= 3
    reliable = all(r >= 0.8 for r in recent)
    within = planned <= capacity
    trusted = reliable and within and steady
    reasons = []
    if not reliable:
        reasons.append(f"Only {round(100 * min(recent))}% of committed work was delivered in the worst of the last 4 cycles.")
    if not within:
        reasons.append(f"The next plan commits {planned} points against {capacity} of capacity.")
    if not steady:
        reasons.append(f"Planning gaps ranged from {min(gaps)} to {max(gaps)} days, so there is no cadence yet.")
    advice = "Keep the plan as it is." if trusted else f"Commit {min(safe, planned)} points, not {planned}, and fix the planning day to every {round(statistics.median(gaps))} days."
    return {"cycles": [{"n": i + 1, "committed": c, "delivered": d, "ratio": round(d / c, 2)} for i, (c, d) in enumerate(cycles)],
            "median_delivered_pct": round(100 * median), "capacity": capacity, "planned": planned, "safe_commitment": safe,
            "gaps": gaps, "steady_cadence": steady, "trusted": trusted, "reasons": reasons, "advice": advice,
            "headline": "The team can trust this plan." if trusted else "The team has little reason to trust this plan yet."}


def report(team: dict, signed: dict, held: dict) -> dict:
    return {"id": team["id"], "title": team["title"], "blurb": team["blurb"], "as_of": AS_OF.isoformat(),
            "how_we_work": priorities(team, signed), "people": one_on_ones(team, held), "planning": plan(team)}
