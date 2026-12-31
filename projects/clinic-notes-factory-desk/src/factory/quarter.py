"""Six made-up candidate investments, the visitor's weights and team size, and the quarter that follows."""

from itertools import combinations

WEEKS = 13
PLANNED_SHARE = 0.4

CANDIDATES = [
    {"id": "scaling", "title": "Scale workers on queue backlog", "reliability": 8, "cost_dollars": 3600, "hours_per_week": 3, "weeks": 4, "needs": []},
    {"id": "safe-logs", "title": "Structured logs with no patient data", "reliability": 6, "cost_dollars": 900, "hours_per_week": 3, "weeks": 5, "needs": []},
    {"id": "triage", "title": "Agent that triages production alarms", "reliability": 5, "cost_dollars": 2700, "hours_per_week": 8, "weeks": 6, "needs": ["safe-logs"]},
    {"id": "plan-checks", "title": "Rules on every Terraform plan", "reliability": 7, "cost_dollars": 300, "hours_per_week": 4, "weeks": 3, "needs": []},
    {"id": "previews", "title": "A preview environment for each change", "reliability": 3, "cost_dollars": 13500, "hours_per_week": 10, "weeks": 9, "needs": []},
    {"id": "canary", "title": "Canary with automatic rollback", "reliability": 9, "cost_dollars": 1800, "hours_per_week": 4, "weeks": 7, "needs": []},
]


def score(c, w):
    return round(w["reliability"] * c["reliability"] / 10 + w["hours"] * c["hours_per_week"] / 10 - w["cost"] * c["cost_dollars"] / 15000, 3)


def plan(weights, team):
    capacity = round(team * WEEKS * PLANNED_SHARE, 1)
    scores = {c["id"]: score(c, weights) for c in CANDIDATES}
    best, best_key = (), (0.0, 0)
    for n in range(1, len(CANDIDATES) + 1):
        for pick in combinations(CANDIDATES, n):
            ids = {c["id"] for c in pick}
            weeks = sum(c["weeks"] for c in pick)
            if weeks > capacity or any(not set(c["needs"]) <= ids or scores[c["id"]] <= 0 for c in pick):
                continue
            key = (round(sum(scores[c["id"]] for c in pick), 3), -weeks)
            if key > best_key:
                best, best_key = pick, key
    chosen, done, spent = [], set(), 0
    waiting = sorted(best, key=lambda c: (-scores[c["id"]] / c["weeks"], c["id"]))
    while waiting:
        c = next(c for c in waiting if set(c["needs"]) <= done)
        waiting.remove(c)
        chosen.append({**c, "score": scores[c["id"]], "from_week": int(spent / team / PLANNED_SHARE) + 1, "to_week": min(WEEKS, -int(-(spent + c["weeks"]) / team // PLANNED_SHARE))})
        done.add(c["id"])
        spent += c["weeks"]
    left = []
    for c in CANDIDATES:
        if c["id"] in done:
            continue
        missing = [n for n in c["needs"] if n not in done]
        if scores[c["id"]] <= 0:
            why = "At these weights its cost outweighs what it gives."
        elif c["weeks"] > capacity:
            why = f"It needs {c['weeks']} engineer-weeks and the quarter has {capacity}."
        elif c["weeks"] <= capacity - spent and missing:
            why = f"It needs {', '.join(missing)} first, and the two together do not pay here."
        else:
            why = f"It needs {c['weeks']} engineer-weeks; {round(capacity - spent, 1)} are free, and dropping a chosen item for it scores no higher."
            if missing:
                why += f" It also needs {', '.join(missing)}."
        left.append({**c, "score": scores[c["id"]], "why": why})
    return {
        "team": team,
        "weights": weights,
        "capacity_weeks": capacity,
        "used_weeks": spent,
        "chosen": chosen,
        "left_out": left,
        "cost_dollars": sum(c["cost_dollars"] for c in chosen),
        "hours_per_week": sum(c["hours_per_week"] for c in chosen),
        "reliability_points": sum(c["reliability"] for c in chosen),
    }
