"""The plan search against a separate plain loop, and the map it starts from."""

import itertools
import math
import random

import pytest

from sharedfate.fate import predict
from sharedfate.plan import Inputs, erlang_c, search
from sharedfate.sample.source import sample_files, sample_traffic
from sharedfate.scan.report import scan


def every_grouping(items):
    if not items:
        yield []
        return
    head, *rest = items
    for size in range(len(rest) + 1):
        for friends in itertools.combinations(rest, size):
            left = [x for x in rest if x not in friends]
            for others in every_grouping(left):
                yield [[head, *friends], *others]


def plain_erlang_c(servers, load):
    if load >= servers:
        return 1.0
    top = load**servers / math.factorial(servers) * servers / (servers - load)
    return top / (sum(load**k / math.factorial(k) for k in range(servers)) + top)


def plain_score(slices, counts, i: Inputs):
    lost = 0.0
    for group, n in zip(slices, counts, strict=True):
        for a in group:
            for b in group:
                if a != b:
                    lost += i.traffic[b] * i.harm[a][b]
        for a in group:
            for b in i.areas:
                if b not in group:
                    lost += i.traffic[b] * i.stays[a][b]
        for servers, hold, rate in [
            (n, i.busy_ms / 1000, sum(i.traffic[b] for b in group) * i.peak / 60),
            (n * i.pool, i.query_ms / 1000, sum(i.traffic[b] * i.uses_db[b] for b in group) * i.peak / 60),
        ]:
            load = rate * hold
            late = 1.0 if load >= servers else plain_erlang_c(servers, load) * math.exp(-(servers / hold - rate))
            lost += rate * 60 * late
    return lost


@pytest.mark.parametrize("seed", range(25))
def test_the_search_finds_the_true_best(seed):
    r = random.Random(seed)
    areas = [f"a{n}" for n in range(r.randint(2, 5))]
    stays = {a: {b: r.choice([0, 0, 0.3]) for b in areas} for a in areas}
    i = Inputs(areas=areas, traffic={a: r.choice([30, 300, 3000, 9000]) for a in areas},
               harm={a: {b: max(stays[a][b], r.choice([0, 0.5, 1])) for b in areas} for a in areas}, stays=stays,
               uses_db={a: r.random() for a in areas}, processes=r.randint(2, 6), pool=r.randint(1, 4),
               db_limit=r.randint(12, 40), db_reserved=2, busy_ms=r.choice([5, 40]), query_ms=r.choice([5, 80]))
    found = search(i)
    best = []
    for slices in every_grouping(areas):
        for counts in itertools.product(range(1, i.processes + 1), repeat=len(slices)):
            if sum(counts) == i.processes and (i.processes + max(counts)) * i.pool <= i.db_limit - 2:
                best.append(plain_score(slices, counts, i))
    if not best:
        assert not found["plans"] and found["refused"] == found["groupings"]
        return
    assert found["plans"][0]["score"] == pytest.approx(min(best), abs=1e-6)
    assert [p["score"] for p in found["plans"]] == sorted(p["score"] for p in found["plans"])
    for plan in found["plans"]:
        assert sum(s["processes"] for s in plan["slices"]) == i.processes


def test_erlang_c_against_the_textbook_sum():
    for servers, load in [(1, 0.5), (4, 3.2), (20, 15)]:
        assert erlang_c(servers, load) == pytest.approx(plain_erlang_c(servers, load))


def test_connections_that_do_not_fit_are_refused():
    areas = ["a", "b"]
    none = {a: dict.fromkeys(areas, 0.0) for a in areas}
    i = Inputs(areas, dict.fromkeys(areas, 60), none, none, dict.fromkeys(areas, 1.0), processes=4, pool=5,
               db_limit=24, db_reserved=0)
    found = search(i)
    assert not found["plans"] and "20 connections" in found["reason"]


def test_above_nine_areas_the_search_says_it_is_greedy():
    areas = [f"a{n}" for n in range(12)]
    harm = {a: {b: float(a == "a3") for b in areas} for a in areas}
    none = {a: dict.fromkeys(areas, 0.0) for a in areas}
    found = search(Inputs(areas, dict.fromkeys(areas, 60), harm, none, dict.fromkeys(areas, 1.0), processes=4,
                          pool=5, db_limit=100))
    assert not found["exact"] and "greedy" in found["reason"]
    assert ["a3"] in [s["areas"] for s in found["plans"][0]["slices"]]


def test_the_map_of_the_sample():
    result = scan(sample_files())
    fate = predict(result, sample_traffic())
    grid = fate["grid"]
    assert all(grid["claims"][b]["lost"] == 1 for b in fate["areas"])
    # The `def` routes of sign-in wait for a thread, its `async def` routes do not.
    assert 0 < grid["notes"]["signin"]["lost"] < 1 and "threads" in grid["notes"]["signin"]["via"]
    assert grid["signin"]["appointments"]["stays"] > 0
    assert grid["appointments"]["therapists"]["stays"] > 0 and grid["appointments"]["payouts"]["stays"] == 0
    assert grid["therapists"]["claims"]["lost"] == 0


def test_the_best_plan_for_the_sample():
    result = scan(sample_files())
    fate = predict(result, sample_traffic())
    found = search(Inputs.from_fate(fate, processes=4, pool=5, db_limit=50))
    assert found["groupings"] == 203
    slices = sorted(sorted(s["areas"]) for s in found["plans"][0]["slices"])
    assert slices == [["appointments", "signin", "therapists"], ["claims"], ["notes"], ["payouts"]]
