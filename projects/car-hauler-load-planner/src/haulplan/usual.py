"""The usual way: oldest promise first, each kind counts as a fixed part of a truck.

The loader then arranges the cars with the same search the planner uses, so it keeps every rule.
A car that does not fit stays behind and the next one in line is tried.
"""

from . import search
from .yard import direction, for_search, sendable

FULL = 2520


def _line(yard):
    return sorted(sendable(yard), key=lambda c: (c["promised"], -c["days_in_yard"], c["id"]))


def _collect(yard, line, parts, truck, fits=None):
    """Take cars from the front of the line until the parts fill the truck."""
    taken, filled = [], 0
    for car in line:
        if direction(yard, car) != direction(yard, line[0]) or filled + parts[car["kind"]] > FULL:
            continue
        if len({c["dealer"] for c in [*taken, car]}) > 3:
            continue
        if search.drive_minutes(yard["dealers"][car["dealer"]]["miles"], truck) > truck["max_drive_minutes"]:
            continue
        if fits and not fits([*taken, car]):
            continue
        taken.append(car)
        filled += parts[car["kind"]]
    return taken


def plan(yard, parts, truck):
    """Returns the plan, the number of loads made by counting, and how many of them fitted no order."""
    line = _line(yard)
    out, loads, refused = [], 0, 0

    def arrange(cars):
        if sum(truck["empty"].values()) + sum(c["weight"] for c in for_search(yard, cars)) > truck["limit"]["gross"]:
            return None
        return search.solve(for_search(yard, cars), truck)

    for number in [t["id"] for t in yard["trucks"] if t["ready"]]:
        if not line:
            break
        taken = _collect(yard, line, parts, truck)
        if not taken:
            break
        loads += 1
        places = arrange(taken)
        if places is None:
            refused += 1
            taken = _collect(yard, line, parts, truck, fits=arrange)
            places = arrange(taken)
        out.append({"truck": number, "places": {str(n): stock for stock, n in places.items()}})
        line = [c for c in line if c["id"] not in places]
    return out, loads, refused
