"""Which work to do before code freeze. Every combination is priced; nothing is estimated by a heuristic."""
from collections.abc import Callable
from itertools import combinations, product

from .rules import HOLD, ON, SILENT

SHARED = "window"
# kind of work -> (engineer days, data scientist days)
COSTS = {"window": (4, 1), "own": (1, 3), "raise": (0, 1), "keep": (3, 0), "upgrade": (6, 0)}


def item(kind: str, fab: str) -> str:
    return kind if kind == SHARED else f"{kind}:{fab}"


def price(work, costs) -> tuple[float, float]:
    """Days for a set of items; the shared fix is one item however many fabs need it."""
    kinds = [w.split(":")[0] for w in set(work)]
    return sum(costs[k][0] for k in kinds), sum(costs[k][1] for k in kinds)


def options(fab: str, kinds: list[str], replay: Callable[[str, tuple], str], costs) -> list[dict]:
    """Every set of work that lifts this fab, without those another set beats at no more days."""
    found = []
    for size in range(len(kinds) + 1):
        for work in combinations(kinds, size):
            found.append({"fab": fab, "work": work, "decision": replay(fab, work)})
    rank = {HOLD: 0, SILENT: 1, ON: 2}

    def beaten(o):
        # The shared fix may already be paid for another fab, so sets with and without it are not compared.
        for p in found:
            if p is o or (SHARED in p["work"]) != (SHARED in o["work"]) or rank[p["decision"]] < rank[o["decision"]]:
                continue
            a, b = price(p["work"], costs), price(o["work"], costs)
            if a[0] <= b[0] and a[1] <= b[1] and (
                    a != b or rank[p["decision"]] > rank[o["decision"]] or found.index(p) < found.index(o)):
                return True
        return False

    return [o for o in found if not beaten(o)]


def _all_plans(menu: dict[str, list[dict]], costs, promised: set[str]) -> list[dict]:
    plans = []
    for shared in (False, True):
        # A fab that does not need the shared fix has the same options with and without it.
        per_fab = [[o for o in opts if (SHARED in o["work"]) == shared] or opts for opts in menu.values()]
        base = costs[SHARED] if shared else (0, 0)
        for pick in product(*per_fab):
            eng, ds = base
            for o in pick:
                for k in o["work"]:
                    if k != SHARED:
                        eng += costs[k][0]
                        ds += costs[k][1]
            on = [i for i, o in enumerate(pick) if o["decision"] == ON]
            silent = [i for i, o in enumerate(pick) if o["decision"] == SILENT]
            kept = sum(pick[i]["fab"] in promised for i in on)
            half = sum(pick[i]["fab"] in promised for i in silent)
            plans.append(((-kept, -len(on), -half, -len(silent), eng + ds, eng, on), eng, ds, pick, shared))
    return plans


def _choose(plans, eng: float, ds: float):
    return min((p for p in plans if p[1] <= eng and p[2] <= ds), key=lambda p: p[0])


def _describe(chosen) -> dict:
    _, eng, ds, pick, shared = chosen
    work = [SHARED] if shared else []
    work += [item(k, o["fab"]) for o in pick for k in o["work"] if k != SHARED]
    return {"work": work, "eng": eng, "ds": ds, "on": [o["fab"] for o in pick if o["decision"] == ON],
            "silent": [o["fab"] for o in pick if o["decision"] == SILENT],
            "hold": [o["fab"] for o in pick if o["decision"] == HOLD]}


def best(menu, costs, eng: float, ds: float, promised: set[str]) -> dict:
    """Promised fabs first, then the most fabs with alarms on, then silent runs, then the fewest days."""
    return _describe(_choose(_all_plans(menu, costs, promised), eng, ds))


def one_more(menu, costs, eng: float, ds: float, promised: set[str]) -> dict | None:
    """The fewest extra days that switch alarms on at one more fab, with every fab of the plan still on."""
    plans = _all_plans(menu, costs, promised)
    now = _describe(_choose(plans, eng, ds))
    # Without this the wider plan could open one fab by giving up another.
    wider = [p for p in plans if -p[0][1] > len(now["on"])
             and all(o["decision"] == ON for o in p[3] if o["fab"] in now["on"])]
    if not wider:
        return None
    extra = min(((max(0, p[1] - eng), max(0, p[2] - ds)) for p in wider), key=lambda x: (x[0] + x[1], x[0]))
    then = _describe(_choose(wider, eng + extra[0], ds + extra[1]))
    return {"eng": extra[0], "ds": extra[1], "fabs": [f for f in then["on"] if f not in now["on"]]}
