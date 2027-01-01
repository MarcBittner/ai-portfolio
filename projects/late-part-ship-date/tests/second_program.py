"""The second program: makes the 60 mornings and works out their right answers.

It shares no code with the app. It uses the CP-SAT solver, which searches every allowed order of work,
and counts a morning only when the solver proves its answer best (OPTIMAL).
Run from the project folder: python tests/second_program.py
"""

import json
import random
from pathlib import Path

from ortools.sat.python import cp_model

DATA = Path(__file__).parents[1] / "src" / "lateship" / "data"
MEASURE_DAYS = 2
HORIZON = 60
QUOTAS = {"wait": 17, "air": 17, "maker": 17, "none": 9}


def last_ready_day(morning, releases):
    """First day on which every robot has left the test stand, with the best order of work."""
    model = cp_model.CpModel()
    length, test = morning["assembly_days"], morning["test_days"]
    benches = [[] for _ in morning["bench_free_from"]]
    for bench, free in enumerate(morning["bench_free_from"]):
        if free:
            benches[bench].append(model.new_interval_var(0, free, free, f"busy{bench}"))
    stand = [model.new_interval_var(day, 1, day + 1, f"closed{day}") for day in morning["stand_closed"]]
    ends = []
    for robot, release in enumerate(releases):
        start = model.new_int_var(release, HORIZON, f"start{robot}")
        chosen = [model.new_bool_var(f"on{robot}_{b}") for b in range(len(benches))]
        model.add_exactly_one(chosen)
        for bench, used in enumerate(chosen):
            benches[bench].append(
                model.new_optional_interval_var(start, length, start + length, used, f"a{robot}_{bench}")
            )
        test_start = model.new_int_var(0, HORIZON, f"test{robot}")
        model.add(test_start >= start + length)
        stand.append(model.new_interval_var(test_start, test, test_start + test, f"t{robot}"))
        ends.append(test_start + test)
    for intervals in benches:
        model.add_no_overlap(intervals)
    model.add_no_overlap(stand)
    last = model.new_int_var(0, HORIZON + test, "last")
    model.add_max_equality(last, ends)
    model.minimize(last)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    solver.parameters.max_time_in_seconds = 30
    status = solver.solve(model)
    if status != cp_model.OPTIMAL:
        raise RuntimeError(f"morning {morning['id']}: not proven best")
    return solver.value(last)


def usable(morning, offer):
    missing = morning["robots"] - morning["motors_in"]
    complete = offer["day"] is not None and offer["pieces"] is not None
    complete = complete and offer.get("unit_price", offer.get("extra_per_piece")) is not None
    if not complete or offer["drawing"] != morning["drawing"] or offer["valid_until"] < 0:
        return False
    return offer["kind"] == "air" or offer["pieces"] >= missing


def answer(morning):
    missing = morning["robots"] - morning["motors_in"]
    supplier_day = morning["planned_supply_day"] + morning["late_days"]
    have = [0] * morning["motors_in"]
    wait = last_ready_day(morning, have + [supplier_day] * missing)
    offers = {"wait": {"usable": True, "ready": wait, "extra": 0}}
    quoted_days = {}
    for offer in morning["offers"]:
        if not usable(morning, offer):
            offers[offer["key"]] = {"usable": False, "ready": None, "extra": None}
            continue
        if offer["kind"] == "air":
            flown = min(offer["pieces"], missing)
            releases = have + [min(offer["day"], supplier_day)] * flown + [supplier_day] * (missing - flown)
            extra = flown * offer["extra_per_piece"]
        else:
            releases = have + [offer["day"] + (MEASURE_DAYS if offer["new_maker"] else 0)] * missing
            extra = missing * (offer["unit_price"] - morning["po_unit_price"])
        offers[offer["key"]] = {"usable": True, "ready": last_ready_day(morning, releases), "extra": extra}
        quoted_days[offer["key"]] = offer["day"]
    order = ["wait"] + [o["key"] for o in morning["offers"]]
    good = [k for k in order if offers[k]["usable"]]
    keepers = [k for k in good if offers[k]["ready"] <= morning["promised_day"]]
    if keepers:
        right = min(keepers, key=lambda k: (offers[k]["extra"], offers[k]["ready"], order.index(k)))
    else:
        right = min(good, key=lambda k: (offers[k]["ready"], offers[k]["extra"], order.index(k)))
    naive = min(quoted_days, key=lambda k: (quoted_days[k], offers[k]["extra"]), default=None)
    return {
        "id": morning["id"],
        "offers": offers,
        "right": right,
        "keeps": bool(keepers),
        "ready": offers[right]["ready"],
        "naive": naive,
    }


def draw(rng, number):
    motors_in = rng.randint(2, 5)
    missing = 8 - motors_in
    morning = {
        "id": number,
        "robots": 8,
        "motors_in": motors_in,
        "drawing": "C",
        "assembly_days": 2,
        "test_days": 1,
        "bench_free_from": [rng.choice([0, 0, 0, 1, 2]) for _ in range(rng.choice([1, 2, 2, 2, 3]))],
        "stand_closed": sorted(rng.sample(range(4, 22), rng.choice([0, 0, 1, 2, 3]))),
        "planned_supply_day": rng.randint(3, 7),
        "late_days": rng.randint(1, 12),
        "po_unit_price": 640,
    }
    on_time = [0] * motors_in + [morning["planned_supply_day"]] * missing
    morning["promised_day"] = last_ready_day(morning, on_time) + rng.randint(0, 4)
    offers = [
        {"key": "air", "kind": "air", "pieces": rng.randint(1, min(3, missing - 1)), "drawing": "C",
         "day": morning["planned_supply_day"] + rng.randint(0, 2), "extra_per_piece": rng.choice([150, 190, 240]),
         "valid_until": 4},
        {"key": "K", "kind": "maker", "pieces": missing, "drawing": "C", "day": rng.randint(3, 8),
         "unit_price": rng.choice([820, 868, 930]), "new_maker": True, "valid_until": 4},
        {"key": "L", "kind": "maker", "pieces": missing, "drawing": "C", "day": rng.randint(6, 11),
         "unit_price": rng.choice([668, 688, 712]), "new_maker": rng.random() < 0.8, "valid_until": 9},
    ]
    if rng.random() < 0.3:
        bad = {"key": "M", "kind": "maker", "pieces": missing, "drawing": "C", "day": rng.randint(2, 3),
               "unit_price": 650, "new_maker": True, "valid_until": 4}
        flaw = rng.choice(["drawing", "pieces", "expired", "unclear"])
        bad.update({"drawing": {"drawing": "B"}, "pieces": {"pieces": missing - 1},
                    "expired": {"valid_until": -1}, "unclear": {"unit_price": None}}[flaw])
        offers.append(bad)
    morning["offers"] = offers
    return morning


def main():
    rng = random.Random(8)
    left = dict(QUOTAS)
    mornings, answers = [], []
    while any(left.values()):
        morning = draw(rng, len(mornings) + 1)
        result = answer(morning)
        bucket = "none" if not result["keeps"] else result["right"]
        bucket = "maker" if bucket in ("K", "L", "M") else bucket
        if not left[bucket]:
            continue
        left[bucket] -= 1
        mornings.append(morning)
        answers.append(result)
    DATA.mkdir(parents=True, exist_ok=True)
    for name, rows in (("mornings.json", mornings), ("answers.json", answers)):
        (DATA / name).write_text("[\n" + ",\n".join(json.dumps(r, sort_keys=True) for r in rows) + "\n]\n")
    flawed = sum(any(not o["usable"] for o in a["offers"].values()) for a in answers)
    trap = sum(a["keeps"] and a["naive"] is not None and a["offers"][a["naive"]]["ready"] > m["promised_day"]
               for m, a in zip(mornings, answers))
    print(len(mornings), QUOTAS, "with an unusable quote:", flawed, "shortest days would miss:", trap)


if __name__ == "__main__":
    main()
