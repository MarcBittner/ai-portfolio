"""The whole day with OR-Tools CP-SAT. Run beforehand; the app only reads the result.

Each truck serves one of four directions, so each direction is solved on its own for 0 to 6 trucks
and the best split of the six trucks is then added up. That keeps a proof of "no better plan".
"""

import os
import time
from itertools import pairwise

from ortools.sat.python import cp_model

from haulplan import search
from haulplan.yard import KINDS, direction, late_days, sendable

TRUCK = search.load_truck()
PLACES = TRUCK["places"]
SECONDS = 60


def load_model(model, cars, stops, x, cargo=None):
    """One truck's rules over x[car, place]. `stops` gives each car's rank on the way."""
    for p in range(9):
        model.add_at_most_one(x[c, p] for c in range(len(cars)) if (c, p) in x)
    for i, axle in enumerate(search.AXLES):
        model.add(sum(PLACES[p]["share"][i] * cars[c]["weight"] * var for (c, p), var in x.items())
                  <= (TRUCK["limit"][axle] - TRUCK["empty"][axle]) * 100)
    model.add(sum(cars[c]["weight"] * var for (c, p), var in x.items())
              <= TRUCK["limit"]["gross"] - sum(TRUCK["empty"].values()))
    ranks = sorted(set(stops))
    here = {}
    for p in range(9):
        for r in ranks:
            here[p, r] = model.new_bool_var("")
            for c in range(len(cars)):
                if stops[c] == r and (c, p) in x:
                    model.add_implication(x[c, p], here[p, r])
    for p, place in enumerate(PLACES):
        for other in place["first_empty"]:
            for r in ranks:
                for later in ranks:
                    if later > r:
                        model.add_bool_or([here[p, r].negated(), here[other - 1, later].negated()])


def eligible(car):
    return [p for p, place in enumerate(PLACES) if all(car[k] <= place[k] for k in ("length", "height", "weight"))]


def one_truck_fits(cars):
    """CP-SAT's answer for one truck, to compare with the search."""
    model = cp_model.CpModel()
    x = {(c, p): model.new_bool_var("") for c, car in enumerate(cars) for p in eligible(car)}
    for c in range(len(cars)):
        model.add_exactly_one(x[c, p] for p in range(9) if (c, p) in x)
    load_model(model, cars, [c["stop"] for c in cars], x)
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = SECONDS
    status = solver.solve(model)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE, cp_model.INFEASIBLE), "no answer is not a no"
    return status != cp_model.INFEASIBLE


def solve_direction(yard, name, trucks, base):
    """Best loads for `trucks` trucks going one way: (late days, -cars, cost, loads, proven).

    Cars of one kind for one dealer are alike on a truck, so the model places groups, not cars.
    Which car of a group goes is settled afterwards: the one promised longest ago first.
    """
    cars = [c for c in sendable(yard) if direction(yard, c) == name]
    groups = {}
    for car in sorted(cars, key=lambda c: (c["promised"], -c["days_in_yard"], c["id"])):
        groups.setdefault((car["kind"], car["dealer"]), []).append(car)
    keys = sorted(groups)
    dealers = sorted({c["dealer"] for c in cars}, key=lambda d: yard["dealers"][d]["miles"])
    sized = [KINDS[kind] for kind, _ in keys]
    stops = [dealers.index(dealer) for _, dealer in keys]
    model = cp_model.CpModel()
    xs, costs, weights = [], [], []
    for _ in range(trucks):
        x = {(g, p): model.new_bool_var("") for g, car in enumerate(sized) for p in eligible(car)}
        load_model(model, sized, stops, x)
        visit = [model.new_bool_var("") for _ in dealers]
        for (g, _p), var in x.items():
            model.add_implication(var, visit[stops[g]])
        model.add(sum(visit) <= 3)
        far = model.new_int_var(0, 1000, "")
        for d, dealer in enumerate(dealers):
            miles = yard["dealers"][dealer]["miles"]
            model.add(far >= miles * visit[d])
            drive = search.drive_minutes(miles, TRUCK)
            pause = TRUCK["break_minutes"] if drive > TRUCK["break_after_minutes"] else 0
            spare = TRUCK["max_duty_minutes"] - TRUCK["loading_minutes"] - drive - pause
            if drive > TRUCK["max_drive_minutes"] or spare < 0:
                model.add(visit[d] == 0)
            else:
                model.add(TRUCK["stop_minutes"] * sum(visit) <= spare).only_enforce_if(visit[d])
        costs.append(far * 2 * TRUCK["dollars_per_mile"] + TRUCK["dollars_per_stop"] * sum(visit))
        weights.append(sum(sized[g]["weight"] * var for (g, _p), var in x.items()))
        xs.append(x)
    if not base:
        for a, b in pairwise(weights):
            model.add(a >= b)
    missed, on = [], []
    for g, key in enumerate(keys):
        taken = [model.new_bool_var("") for _ in groups[key]]
        for a, b in pairwise(taken):
            model.add_implication(b, a)
        model.add(sum(taken) == sum(var for x in xs for (group, _p), var in x.items() if group == g))
        on += taken
        missed += [late_days(yard, car) * (1 - var) for car, var in zip(groups[key], taken)]
    # Cars that stay where the prepared day had them, so one more car does not reshuffle the yard.
    kind_of = {c["id"]: (c["kind"], c["dealer"]) for c in cars}
    kept = [x[keys.index(kind_of[stock]), int(spot) - 1]
            for x, places in zip(xs, base or []) for spot, stock in places.items() if stock in kind_of]
    model.minimize(10**9 * sum(missed) - 10**7 * sum(on) + 100 * sum(costs) - sum(kept))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = SECONDS
    solver.parameters.random_seed = 1
    status = solver.solve(model)
    assert status in (cp_model.OPTIMAL, cp_model.FEASIBLE), solver.status_name(status)
    waiting = {key: list(group) for key, group in groups.items()}
    loads = []
    for i, x in enumerate(xs):
        load = {}
        chosen = sorted((p, g) for (g, p), var in x.items() if solver.value(var))
        before = (base or [])[i] if base and i < len(base) else {}
        # A car that keeps its place is named first, then the others from the front of the queue.
        for p, g in chosen:
            old = before.get(str(p + 1))
            same = next((c for c in waiting[keys[g]] if c["id"] == old), None)
            if same:
                load[str(p + 1)] = old
                waiting[keys[g]].remove(same)
        for p, g in chosen:
            if str(p + 1) not in load:
                load[str(p + 1)] = waiting[keys[g]].pop(0)["id"]
        loads.append(load)
    took = {stock for load in loads for stock in load.values()}
    return (
        sum(late_days(yard, car) for car in cars if car["id"] not in took),
        -len(took),
        int(sum(solver.value(cost) for cost in costs)),
        loads,
        status == cp_model.OPTIMAL,
    )


def solve_day(yard, base=None):
    """base: the prepared day's plan, kept as far as it can be. Returns (plan, proven)."""
    ready = [t["id"] for t in yard["trucks"] if t["ready"]]
    names = sorted({d["direction"] for d in yard["dealers"].values()})
    by_id = {c["id"]: c for c in yard["cars"]}
    options = {}
    for name in names:
        own = [t for t in base or [] if direction(yard, by_id[next(iter(t["places"].values()))]) == name]
        options[name] = []
        for k in range(len(ready) + 1):
            kept = [t["places"] for t in own[:k]] if base else None
            begun = time.time()
            options[name].append(solve_direction(yard, name, k, kept))
            if os.environ.get("SOLVE_LOG"):
                late, cars, cost, _, proven = options[name][-1]
                print(name, k, late, -cars, cost, proven, f"{time.time() - begun:.1f}s", flush=True)
    # best[n]: the smallest (late days, -cars, cost) over the directions so far with n trucks.
    best = {0: ((0, 0, 0), [])}
    for name in names:
        step = {}
        for used, (value, chosen) in best.items():
            for k, option in enumerate(options[name]):
                if used + k > len(ready):
                    break
                total = tuple(a + b for a, b in zip(value, option[:3]))
                if used + k not in step or total < step[used + k][0]:
                    step[used + k] = (total, [*chosen, (name, option[3])])
        best = step
    _, chosen = min(best.values(), key=lambda pair: pair[0])
    loads = [(name, load) for name, many in chosen for load in many if load]
    numbers = {}
    if base:
        spare = list(ready)
        for i, (_name, load) in enumerate(loads):
            same = max(base, key=lambda t: len(set(t["places"].values()) & set(load.values())))
            if same["truck"] in spare and set(same["places"].values()) & set(load.values()):
                numbers[i] = same["truck"]
                spare.remove(same["truck"])
        for i in range(len(loads)):
            numbers.setdefault(i, spare.pop(0) if i not in numbers else None)
    plan = [{"truck": numbers.get(i, ready[i]), "places": load} for i, (_name, load) in enumerate(loads)]
    return sorted(plan, key=lambda t: t["truck"]), all(o[4] for many in options.values() for o in many)
