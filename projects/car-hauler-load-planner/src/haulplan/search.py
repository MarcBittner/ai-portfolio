"""One truck: which car stands where.

A car is a dict with id, length, height, weight and stop (0 is the first dealer on the way).
The search tries every order, so "no" means no order of these cars works.
"""

import json
from itertools import combinations
from pathlib import Path

DATA = Path(__file__).parent / "data"
AXLES = ("front", "middle", "rear")
# When more than one rule alone would open the load, the first of these is the one named.
RULES = ("order", "rear", "middle", "front", "place_weight", "tall", "long")
DIMENSION = {"tall": "height", "long": "length", "place_weight": "weight"}


def load_truck():
    return json.loads((DATA / "truck.json").read_text())


def drive_minutes(miles, truck):
    return (miles * 60 + truck["speed_mph"] - 1) // truck["speed_mph"]


def solve(cars, truck, relax=frozenset(), minimise=None, base=None):
    """Places as {car id: place number}, or None.

    With `minimise`, the arrangement with the smallest excess over that rule, which is then
    not enforced. With minimise="moves", the one that moves the fewest cars out of `base`.
    """
    places = truck["places"]
    if len(cars) > len(places):
        return None
    if minimise and minimise != "moves":
        relax = relax | {minimise}

    def fits(car, place):
        return all(rule in relax or car[key] <= place[key] for rule, key in DIMENSION.items())

    allowed = {car["id"]: [i for i, p in enumerate(places) if fits(car, p)] for car in cars}
    order = sorted(cars, key=lambda c: (len(allowed[c["id"]]), -c["weight"], c["height"], c["length"], c["stop"]))
    shape = [(c["length"], c["height"], c["weight"], c["stop"], (base or {}).get(c["id"])) for c in order]
    # Weights that remain after the first n cars, heaviest first, for the lower bound.
    rest = [sorted((c["weight"] for c in order[n:]), reverse=True) for n in range(len(order) + 1)]
    empty = [truck["empty"][a] * 100 for a in AXLES]
    limit = [truck["limit"][a] * 100 for a in AXLES]
    enforced = [i for i, a in enumerate(AXLES) if a not in relax]
    first_empty = [{n - 1 for n in p["first_empty"]} for p in places]
    at = {}
    best = [None, None]

    def excess(car, place, so_far, load):
        if minimise == "moves":
            return so_far + (car["id"] in base and base[car["id"]] != place + 1)
        if minimise in DIMENSION:
            key = DIMENSION[minimise]
            return max(so_far, car[key] - places[place][key])
        if minimise in AXLES:
            i = AXLES.index(minimise)
            return max(0, -(-(load[i] - limit[i]) // 100))
        return 0

    def blocked(car, place):
        if "order" in relax:
            return False
        for other, there in at.values():
            # `other` has to be off before the car at `place` can leave, or the other way round.
            if there in first_empty[place] and other["stop"] > car["stop"]:
                return True
            if place in first_empty[there] and car["stop"] > other["stop"]:
                return True
        return False

    def too_heavy(n, load, free):
        """True when even the kindest order of the remaining cars breaks an axle limit."""
        for i in enforced:
            shares = sorted(places[p]["share"][i] for p in free)
            if load[i] + sum(w * s for w, s in zip(rest[n], shares)) > limit[i]:
                return True
        if "middle" not in relax and "rear" not in relax:
            shares = sorted(places[p]["share"][1] + places[p]["share"][2] for p in free)
            if load[1] + load[2] + sum(w * s for w, s in zip(rest[n], shares)) > limit[1] + limit[2]:
                return True
        return False

    def bound(n, load, free, so_far):
        if minimise in AXLES:
            i = AXLES.index(minimise)
            shares = sorted(places[p]["share"][i] for p in free)
            least = load[i] + sum(w * s for w, s in zip(rest[n], shares))
            return max(so_far, -(-(least - limit[i]) // 100))
        return so_far

    def step(n, load, free, so_far):
        if best[0] is not None and (minimise is None or bound(n, load, free, so_far) >= best[0]):
            return
        if too_heavy(n, load, free):
            return
        if n == len(order):
            best[0], best[1] = so_far, {cid: there + 1 for cid, (_, there) in at.items()}
            return
        car = order[n]
        # Two cars alike in everything are interchangeable: try them in one order only.
        after = at[order[n - 1]["id"]][1] if n and shape[n - 1] == shape[n] else -1
        spots = [p for p in allowed[car["id"]] if p in free and p > after]
        if minimise == "moves" and car["id"] in base:
            spots.sort(key=lambda p: p + 1 != base[car["id"]])
        for p in spots:
            if blocked(car, p):
                continue
            new = [load[i] + places[p]["share"][i] * car["weight"] for i in range(3)]
            at[car["id"]] = (car, p)
            step(n + 1, new, free - {p}, excess(car, p, so_far, new))
            del at[car["id"]]

    step(0, empty, frozenset(range(len(places))), 0)
    return best[1]


def _smallest_excess(cars, truck, rule):
    places = solve(cars, truck, minimise=rule)
    by_id = {c["id"]: c for c in cars}
    spots = truck["places"]
    if rule in DIMENSION:
        key = DIMENSION[rule]
        return max(by_id[cid][key] - spots[n - 1][key] for cid, n in places.items())
    i = AXLES.index(rule)
    load = truck["empty"][rule] * 100 + sum(spots[n - 1]["share"][i] * by_id[cid]["weight"] for cid, n in places.items())
    return -(-(load - truck["limit"][rule] * 100) // 100)


def why_not(cars, truck):
    """The rule whose absence alone lets the load fit, else two rules, else "several"."""
    for rule in RULES:
        if solve(cars, truck, relax=frozenset({rule})):
            return rule, None if rule == "order" else _smallest_excess(cars, truck, rule)
    for pair in combinations(RULES, 2):
        if solve(cars, truck, relax=frozenset(pair)):
            return "+".join(sorted(pair, key=("tall", "long", *RULES).index)), None
    return "several", None


def judge(cars, truck, miles):
    def no(rule, excess):
        return {"fits": False, "places": None, "rule": rule, "excess": excess}

    if drive_minutes(miles, truck) > truck["max_drive_minutes"]:
        return no("far", drive_minutes(miles, truck) - truck["max_drive_minutes"])
    total = sum(truck["empty"].values()) + sum(c["weight"] for c in cars)
    if total > truck["limit"]["gross"]:
        return no("gross", total - truck["limit"]["gross"])
    if len(cars) > len(truck["places"]):
        return no("places", len(cars) - len(truck["places"]))
    places = solve(cars, truck)
    if places is None:
        return no(*why_not(cars, truck))
    return {"fits": True, "places": places, "rule": None, "excess": None}
