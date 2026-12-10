"""Four synthetic teams of a consumer money app. Every status is computed here, not by a model."""

TEAMS = [
    {"id": "cards", "name": "Card and spend", "engineers": 9, "deploys_week": 11, "lead_days": 2.1,
     "fail_pct": 19, "slo": 99.95, "actual": 99.88, "peak_load_pct": 41,
     "outcome": "Card payments approved", "now": 95.8, "target": 97.0},
    {"id": "money", "name": "Deposits and transfers", "engineers": 7, "deploys_week": 6, "lead_days": 3.4,
     "fail_pct": 8, "slo": 99.95, "actual": 99.97, "peak_load_pct": 34,
     "outcome": "New users who set up direct deposit", "now": 22.0, "target": 25.0},
    {"id": "credit", "name": "Borrowing and credit building", "engineers": 8, "deploys_week": 0.5,
     "lead_days": 12.0, "fail_pct": 11, "slo": 99.9, "actual": 99.94, "peak_load_pct": 19,
     "outcome": "Repayments made on time", "now": 91.5, "target": 93.0},
    {"id": "mobile", "name": "Mobile app and onboarding", "engineers": 10, "deploys_week": 4, "lead_days": 5.0,
     "fail_pct": 9, "slo": 99.9, "actual": 99.95, "peak_load_pct": 22,
     "outcome": "Sign-ups that finish onboarding", "now": 68.0, "target": 65.0},
]
BY_ID = {t["id"]: t for t in TEAMS}

GROWTH = (1, 3, 5)
MAX_PEAK_PCT = 80


def budget_used_pct(t: dict) -> int:
    return round((100 - t["actual"]) / (100 - t["slo"]) * 100)


def score(t: dict, growth: int = 1) -> dict:
    used = budget_used_pct(t)
    peak = t["peak_load_pct"] * growth
    slow = t["lead_days"] > 7 or t["deploys_week"] < 1
    problems = []
    if used > 100:
        problems.append(f"error budget {used}% used: customers see more failures than we promised")
    if peak > MAX_PEAK_PCT:
        problems.append(f"peak load reaches {peak}% of capacity at {growth}x users")
    if slow:
        problems.append(f"changes take {t['lead_days']:g} days to reach customers")
    if t["fail_pct"] > 15:
        problems.append(f"{t['fail_pct']}% of deploys cause a problem")
    if used > 100:
        status, move = "STABILIZE", "Freeze features on this team until the error budget recovers."
    elif peak > MAX_PEAK_PCT:
        status, move = "SCALE FIRST", "Fund capacity and a load test before the next audience push."
    elif slow:
        status, move = "UNBLOCK DELIVERY", "Find the queue (review, QA or release approval) and remove it."
    else:
        status, move = "ON TRACK", "Leave the team alone and keep it shipping."
    return {**t, "budget_used": used, "peak_at_growth": peak, "status": status, "move": move,
            "problems": problems, "outcome_met": t["now"] >= t["target"]}


def scorecard(growth: int = 1) -> dict:
    cards = [score(t, growth) for t in TEAMS]
    return {"growth": growth, "teams": cards,
            "engineers": sum(t["engineers"] for t in cards),
            "on_track": sum(c["status"] == "ON TRACK" for c in cards),
            "outcomes_met": sum(c["outcome_met"] for c in cards)}


def facts_note(sc: dict) -> str:
    out = (f"At {sc['growth']}x users, {sc['on_track']} of {len(sc['teams'])} teams are on track and "
           f"{sc['outcomes_met']} of {len(sc['teams'])} customer outcomes are at target.")
    for c in sc["teams"]:
        if c["status"] != "ON TRACK":
            out += f" {c['name']}: {c['problems'][0]}. Next move: {c['move']}"
    return out
