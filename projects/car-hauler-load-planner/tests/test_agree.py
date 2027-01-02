"""200 random loads: the search in plain Python and CP-SAT must say the same. Any difference stops the build."""

import random
import time

from solve import one_truck_fits

from haulplan import check, search, yard

TRUCK = search.load_truck()


def random_load(rng):
    kinds = list(yard.KINDS)
    weights = [2, 4, 4, 3, 3, 1, 1, 3, 2]
    return [{"id": f"c{i}", "stop": rng.randrange(3), "kind": kind, **yard.KINDS[kind]}
            for i, kind in enumerate(rng.choices(kinds, weights, k=rng.randint(4, 9)))]


def test_the_two_searches_agree_and_every_yes_passes_the_checker():
    rng = random.Random(7)
    answers = {True: 0, False: 0}
    slowest = 0
    for number in range(200):
        load = random_load(rng)
        heavy = sum(TRUCK["empty"].values()) + sum(c["weight"] for c in load) > TRUCK["limit"]["gross"]
        begun = time.perf_counter()
        places = None if heavy else search.solve(load, TRUCK)
        slowest = max(slowest, time.perf_counter() - begun)
        assert (places is not None) == one_truck_fits(load), (number, load)
        answers[places is not None] += 1
        if places:
            dealers = {f"D{s}": {"direction": "North", "miles": 10 + s, "open": True} for s in range(3)}
            cars = [{**c, "dealer": f"D{c['stop']}", "promised": "2027-01-04"} for c in load]
            made = {"date": "2027-01-04", "trucks": [{"id": 1, "ready": True}], "dealers": dealers, "cars": cars}
            plan = [{"truck": 1, "places": {str(n): c for c, n in places.items()}}]
            assert check.check(made, plan)["problems"] == []
    assert min(answers.values()) >= 30, answers
    assert slowest < 1
