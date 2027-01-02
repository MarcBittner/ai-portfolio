"""Which order the other accounts should follow, once the visitor has picked the first one."""

from datetime import date
from itertools import permutations

from tenantstops.finder import find

SATURDAYS = ["2027-01-23", "2027-02-06", "2027-02-20", "2027-03-06", "2027-03-20", "2027-04-03"]


def old_accounts(ex: dict) -> list[str]:
    return [a["key"] for a in ex["accounts"] if not a["main"]]


def best_order(ex: dict, first: str) -> dict:
    found = {a: find(ex, a)["stops"] for a in old_accounts(ex)}
    # A program whose own account has not moved yet is let in now and replaced when its account follows.
    crossing = [(s["caller_account"], a) for a, stops in found.items() for s in stops
                if s["kind"] == "app" and s["caller_account"] in found and s["caller_account"] != a]

    def score(order: tuple[str, ...]) -> tuple[int, int]:
        at = {a: i for i, a in enumerate(order)}
        twice = sum(1 for home, target in crossing if at[target] < at[home])
        return twice, len(found[order[1]]) if len(order) > 1 else 0

    rest = [a for a in found if a != first]
    order = min(((first, *p) for p in permutations(rest)), key=score)
    locked = bool(find(ex, first)["locks"])
    days = SATURDAYS[1 if locked else 0:][:len(order)]
    return {"order": list(order), "dates": days, "twice": score(order)[0],
            "first_stops": len(found[first]), "locked": locked,
            "earliest": date.fromisoformat(days[0]).isoformat()}
