import itertools
import random

import pytest

from rankdesk.plan import Unit, solve

H = {"dev": 10, "content": 10, "claims": 0}


def unit(i, value, dev=0, content=0, pages=(), needs=(), pinned=False):
    return Unit(id=i, members=[i], value=value, hours={"dev": dev, "content": content, "claims": 0},
                pages=set(pages), needs=set(needs), pinned=pinned)


def test_two_medium_jobs_beat_one_large_one():
    assert solve([unit("a", 100, dev=10), unit("b", 60, dev=5), unit("c", 60, dev=5)], H) == {"b", "c"}


def test_one_change_per_page():
    assert solve([unit("a", 100, dev=1, pages=["p"]), unit("b", 60, dev=1, pages=["p"])], H) == {"a"}


def test_groundwork_comes_with_the_work_that_pays_for_it():
    ground, big = unit("g", 0, dev=6), unit("b", 100, content=5, needs=["g"])
    other = unit("o", 60, dev=6)
    assert solve([ground, big, other], H) == {"g", "b"}
    assert solve([ground, unit("b", 50, content=5, needs=["g"]), other], H) == {"o"}
    assert solve([ground], H) == set()


def test_forced_work_must_still_fit():
    units = [unit("a", 100, dev=10), unit("b", 1, dev=8)]
    assert solve(units, H, force={"b"}) == {"b"}
    assert solve([unit("a", 1, dev=11)], H, force={"a"}) is None


def test_matches_a_full_search_on_random_months():
    rng = random.Random(7)
    for _ in range(40):
        units = [unit(str(i), rng.randint(0, 100), rng.randint(0, 6), rng.randint(0, 6),
                      pages=rng.sample("pqrstu", 1), needs=[str(rng.randrange(i))] if i and rng.random() < .3 else [])
                 for i in range(9)]
        best = 0
        for n in range(10):
            for combo in itertools.combinations(units, n):
                ids = {u.id for u in combo}
                pages = [p for u in combo for p in u.pages]
                if (sum(u.hours["dev"] for u in combo) <= 10 and sum(u.hours["content"] for u in combo) <= 10
                        and len(set(pages)) == len(pages) and all(u.needs <= ids for u in combo)):
                    best = max(best, sum(u.value for u in combo))
        got = solve(units, H)
        assert sum(u.value for u in units if u.id in got) == pytest.approx(best)
