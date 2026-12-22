"""Forecast each initiative from the people on it and the agent lanes they have time to review."""
from math import ceil

WEEK_HOURS = 40
MAX_REVIEW_HOURS = 24
HAND_POINTS = 10
LANE_POINTS = 8
REVIEW_HOURS = {"low": 4, "medium": 6, "high": 10}
MAX_LANES = 8

INITIATIVES = [
    {"id": "quote", "name": "Broker quote turnaround", "risk": "low", "why_risk": "no money or health data",
     "points": 240, "weeks_left": 8, "lanes": 4},
    {"id": "claims", "name": "Claims intake triage", "risk": "high", "why_risk": "reads medical records",
     "points": 200, "weeks_left": 8, "lanes": 6},
    {"id": "policy", "name": "Policy admin for our own carrier", "risk": "high", "why_risk": "moves premium",
     "points": 300, "weeks_left": 10, "lanes": 5},
    {"id": "assist", "name": "Underwriter assistant", "risk": "medium", "why_risk": "suggests, a person decides",
     "points": 260, "weeks_left": 6, "lanes": 3},
    {"id": "audit", "name": "SOC 2 and NYDFS evidence", "risk": "medium", "why_risk": "auditors read it",
     "points": 120, "weeks_left": 9, "lanes": 2},
]

PEOPLE = {"Ada": "quote", "Bram": "quote", "Chen": "claims", "Dee": "policy", "Emil": "policy",
          "Farah": "policy", "Gus": "assist", "Hana": "assist", "Ivo": "audit"}


class BadPlan(ValueError):
    pass


def default_plan() -> dict:
    return {"people": dict(PEOPLE), "lanes": {i["id"]: i["lanes"] for i in INITIATIVES}}


def check_plan(plan: object) -> dict:
    ids = {i["id"] for i in INITIATIVES}
    if not isinstance(plan, dict) or not isinstance(plan.get("people"), dict) or not isinstance(plan.get("lanes"), dict):
        raise BadPlan("plan needs people and lanes")
    people, lanes = plan["people"], plan["lanes"]
    if set(people) != set(PEOPLE) or not all(isinstance(v, str) and v in ids for v in people.values()):
        raise BadPlan("every engineer needs exactly one initiative")
    if set(lanes) != ids or not all(type(v) is int and 0 <= v <= MAX_LANES for v in lanes.values()):
        raise BadPlan(f"agent lanes are whole numbers from 0 to {MAX_LANES}")
    return {"people": people, "lanes": lanes}


def forecast_one(item: dict, engineers: list[str], lanes: int) -> dict:
    n = len(engineers)
    hours = REVIEW_HOURS[item["risk"]]
    fed = min(lanes, (n * MAX_REVIEW_HOURS) // hours)
    review = fed * hours
    hand = n * HAND_POINTS * (1 - review / (n * WEEK_HOURS)) if n else 0
    weekly = hand + fed * LANE_POINTS
    weeks = ceil(item["points"] / weekly) if weekly else None
    on_track = weeks is not None and weeks <= item["weeks_left"]
    idle = lanes - fed
    if n == 0:
        note = "No engineer: nothing moves and no agent output gets reviewed."
    elif idle:
        waiting = f"{idle} agent lane{'s' if idle > 1 else ''} waiting on review."
        note = f"On track. {waiting} Drop them or add a reviewer." if on_track else f"{waiting} More lanes will not help; add a reviewer."
    elif not on_track and (n * MAX_REVIEW_HOURS - review) >= hours and lanes < MAX_LANES:
        note = "Late, but reviewers have spare hours: another agent lane helps."
    elif not on_track:
        note = "Late: needs another engineer."
    elif n == 1:
        note = "On track, but one person holds all the context."
    else:
        note = "On track."
    return {**{k: item[k] for k in ("id", "name", "risk", "why_risk", "points", "weeks_left")},
            "engineers": engineers, "lanes": lanes, "lanes_fed": fed, "lanes_idle": idle,
            "review_hours": review, "review_capacity": n * MAX_REVIEW_HOURS,
            "weekly_points": round(weekly, 1), "weeks_needed": weeks, "on_track": on_track, "note": note}


def forecast(plan: dict) -> dict:
    rows = [forecast_one(i, sorted(p for p, at in plan["people"].items() if at == i["id"]), plan["lanes"][i["id"]])
            for i in INITIATIVES]
    return {"initiatives": rows,
            "on_track": sum(r["on_track"] for r in rows),
            "total": len(rows),
            "idle_lanes": sum(r["lanes_idle"] for r in rows),
            "single_owner": [r["name"] for r in rows if len(r["engineers"]) == 1]}
