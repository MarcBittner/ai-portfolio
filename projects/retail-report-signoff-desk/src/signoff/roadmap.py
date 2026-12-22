"""What to build, in what order, at what cost and what it is worth. All estimates are invented inputs."""

from __future__ import annotations

# weeks of build, run cost per month, team hours saved per month, yearly client revenue protected, yearly new revenue,
# chance the revenue effect happens, what it depends on
BUILDS = [
    {"id": "certified", "name": "Certified retail dataset and glossary", "weeks": 4, "run": 400, "hours": 60,
     "retain": 300000, "win": 0, "odds": 0.4, "needs": []},
    {"id": "tieout", "name": "Automated tie-out before every client report", "weeks": 3, "run": 150, "hours": 90,
     "retain": 250000, "win": 0, "odds": 0.4, "needs": ["certified"]},
    {"id": "suite", "name": "Self-serve client dashboard suite", "weeks": 6, "run": 700, "hours": 70,
     "retain": 200000, "win": 180000, "odds": 0.35, "needs": ["certified"]},
    {"id": "pitch", "name": "Pitch builder from syndicated and retailer data", "weeks": 3, "run": 250, "hours": 45,
     "retain": 0, "win": 260000, "odds": 0.3, "needs": ["certified"]},
    {"id": "geo", "name": "AI shopping assistant visibility tracking", "weeks": 5, "run": 900, "hours": 10,
     "retain": 60000, "win": 320000, "odds": 0.25, "needs": ["certified"]},
    {"id": "alerts", "name": "Out-of-stock and price change alerts", "weeks": 2, "run": 200, "hours": 30,
     "retain": 120000, "win": 0, "odds": 0.3, "needs": []},
    {"id": "recaps", "name": "First-draft weekly recaps with number checking", "weeks": 2, "run": 300, "hours": 80,
     "retain": 0, "win": 0, "odds": 0.0, "needs": ["tieout"]},
]
GOALS = {"balanced": (1.0, 1.0, 1.0), "retain": (2.0, 0.5, 1.0), "win": (0.5, 2.0, 1.0), "hours": (0.5, 0.5, 2.0)}


def _yearly(build: dict, rate: float, goal: str) -> tuple[float, float]:
    """(expected yearly value net of run cost, the same with the goal's weights applied for ranking)."""
    retain, win, hours = build["retain"] * build["odds"], build["win"] * build["odds"], build["hours"] * 12 * rate
    w_retain, w_win, w_hours = GOALS[goal]
    run = build["run"] * 12
    return retain + win + hours - run, retain * w_retain + win * w_win + hours * w_hours - run


def plan(capacity_weeks: int, rate: float, week_cost: float, goal: str) -> dict:
    done: list[str] = []
    steps = []
    left = list(BUILDS)
    used = 0
    while left:
        ready = [b for b in left if all(n in done for n in b["needs"])]
        unlocks = {b["id"]: sum(max(_yearly(o, rate, goal)[1], 0) for o in left if b["id"] in o["needs"]) for b in ready}
        best = max(ready, key=lambda b: (_yearly(b, rate, goal)[1] + 0.25 * unlocks[b["id"]]) / b["weeks"])
        left.remove(best)
        done.append(best["id"])
        value = _yearly(best, rate, goal)[0]
        cost = best["weeks"] * week_cost
        used += best["weeks"]
        steps.append({
            "name": best["name"], "weeks": best["weeks"], "ends_week": used, "this_quarter": used <= capacity_weeks,
            "build_cost": cost, "run_cost_year": best["run"] * 12, "value_year": round(value),
            "payback_months": round(12 * cost / value, 1) if value > 0 else None,
            "needs": [next(b["name"] for b in BUILDS if b["id"] == n) for n in best["needs"]],
            "hours_month": best["hours"], "retain": best["retain"], "win": best["win"], "odds": best["odds"],
        })
    funded = [s for s in steps if s["this_quarter"]]
    cost = sum(s["build_cost"] + s["run_cost_year"] for s in funded)
    value = sum(s["value_year"] for s in funded)
    hours = sum(s["hours_month"] for s in funded)
    case = (f"Ask: {sum(s['weeks'] for s in funded)} build weeks this quarter, ${cost:,.0f} including a year of "
            f"running cost. Return: about ${value:,.0f} a year and {hours} team hours a month. "
            f"Start with: {funded[0]['name']}." if funded else "No build fits in the capacity given.")
    return {"steps": steps, "case": case}
