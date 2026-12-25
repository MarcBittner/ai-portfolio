"""Finds the plan for a budget of engineer-weeks: defect limits first, then the most waiting hours saved, then the lower cost."""
from itertools import combinations

from .records import Change
from .replay import OPTIONS, Rules, replay

SETS = [frozenset(c) for n in range(len(OPTIONS) + 1) for c in combinations(OPTIONS, n)]


def cost(bought, costs: dict[str, int]) -> int:
    return sum(costs[o] for o in bought)


def score(changes: list[Change], bought, limit: float, rules: Rules) -> tuple[float, float]:
    r = replay(changes, set(bought), rules)
    return round(max(0.0, r.major - limit), 6), round(r.hours, 6)


def fronts(areas: dict[str, list[Change]], costs: dict[str, int], limits: dict[str, float], rules: Rules) -> list[dict]:
    """For each area the best set of investments at each exact cost."""
    out = []
    for area, changes in areas.items():
        best: dict[int, tuple] = {}
        for s in SETS:
            w = cost(s, costs)
            key = (*score(changes, s, limits[area], rules), len(s), sorted(s))
            if w not in best or key < best[w][0]:
                best[w] = (key, s)
        out.append(best)
    return out


def combine(front: list[dict], budget: int) -> dict[int, tuple]:
    """Best total (excess, hours) for each exact spend up to the budget. Areas add up, so one pass per area is exact."""
    table: dict[int, tuple] = {0: (0.0, 0.0, ())}
    for best in front:
        following: dict[int, tuple] = {}
        for spent, (excess, hours, picks) in table.items():
            for w, (key, s) in best.items():
                if spent + w <= budget:
                    new = (round(excess + key[0], 6), round(hours + key[1], 6), (*picks, s))
                    if spent + w not in following or new[:2] < following[spent + w][:2]:
                        following[spent + w] = new
        table = following
    return table


def best_plan(areas: dict, costs: dict, budget: int, limits: dict, rules: Rules, front: list[dict] | None = None) -> dict[str, set]:
    table = combine(front or fronts(areas, costs, limits, rules), budget)
    spent = min(table, key=lambda w: (*table[w][:2], w))
    return {a: set(s) for a, s in zip(areas, table[spent][2], strict=True)}


def evaluate(areas: dict, plan: dict, costs: dict, limits: dict, rules: Rules) -> dict:
    rows, base = [], []
    for area, changes in areas.items():
        bought = set(plan.get(area, ()))
        now, then = replay(changes, set(), rules), replay(changes, bought, rules)
        base.append(now)
        rows.append({"area": area, "bought": [o for o in OPTIONS if o in bought], "weeks": cost(bought, costs), "limit": limits[area],
                     "now": vars(now), "then": vars(then), "over": round(max(0.0, then.major - limits[area]), 6)})
    return {"areas": rows, "weeks": sum(r["weeks"] for r in rows), "excess": round(sum(r["over"] for r in rows), 6),
            "hours": sum(r["then"]["hours"] for r in rows), "hours_now": sum(b.hours for b in base),
            "major": sum(r["then"]["major"] for r in rows), "major_now": sum(b.major for b in base)}


def plan_report(areas: dict, costs: dict, budget: int, limits: dict, rules: Rules) -> dict:
    front = fronts(areas, costs, limits, rules)
    plan = best_plan(areas, costs, budget, limits, rules, front)
    out = evaluate(areas, plan, costs, limits, rules)
    everything = combine(front, sum(max(b) for b in front))
    enough = [w for w, t in everything.items() if t[0] == 0]
    return {**out, "plan": {a: r["bought"] for a, r in zip(areas, out["areas"], strict=True)},
            "limits_met": out["excess"] == 0, "weeks_needed": min(enough) if enough else None}
