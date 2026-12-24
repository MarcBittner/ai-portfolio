"""Random small books, solved a second way: every person, every date choice, checked day by day."""
import random
from itertools import product

import pytest
from helpers import book, college, person, work

from promise.choose import NEVER, Choices, choose
from promise.days import timetable
from promise.tables import SET_BY, Item

FRIDAYS = ["2026-10-07", "2026-10-09", "2026-10-13", "2026-10-16"]


def random_book(rng):
    people = [person(n, rng.choice(["policy", "retest", "policy;retest"]), rng.choice(["North", "South", "North;South"]),
                     rng.choice([10, 15, 20])) for n in ("Ana", "Ben")]
    colleges = [college(c, "policy;retest", notice=rng.choice([0, 4]), handover=rng.choice([0, 3]),
                        access=rng.choice([0, 2])) for c in ("North", "South")]
    items = [work(f"w{i}", rng.randint(3, 16), rng.choice(FRIDAYS), rng.choice(["incident", "law", "contract", "us"]),
                  rng.choice(["", "2026-10-20", "2026-10-23"]), rng.choice(["low", "medium", "high"]),
                  rng.choice(["Ana", "Ben"]), rng.choice(["policy", "retest"]), rng.choice(["North", "South"]))
             for i in range(4)]
    return book(people, colleges, items)


def best(b):
    """The first six ranks: missed incident, law, contract and own dates, days late, and risk carried by moves."""
    cal = b.calendar

    def ways(i: Item):
        def cost(rank, value, late_days=0):
            score = [0] * 6
            score[rank] = value
            if rank < 4 and i.set_by != "us":
                score[4] = i.risk * late_days
            return score

        missed = SET_BY.index(i.set_by)
        yield cost(missed, i.risk, NEVER), None, None
        for p in b.people:
            if i.needs in p.skills:
                yield [0] * 6, p, i.due
                if i.can_move(b):
                    yield cost(5, i.set_by == "contract" and i.risk * cal.between(i.due, i.move_to)), p, i.move_to
                for friday in (cal.day(n * 5 - 1) for n in range(1, 5)):
                    if friday > i.due:
                        yield cost(missed, i.risk, cal.between(i.due, friday)), p, friday

    plans = [([sum(c) for c in zip(*(way[0] for way in pick), strict=True)], n, pick)
             for n, pick in enumerate(product(*[list(ways(i)) for i in b.work]))]
    for score, _, pick in sorted(plans, key=lambda x: x[:2]):
        jobs = {p.name: [] for p in b.people}
        for i, (_, p, by) in zip(b.work, pick, strict=True):
            if p:
                jobs[p.name].append((i.id, b.hours_for(i, p), b.start_for(i, p), by))
        if all(timetable(cal, p.week_hours, jobs[p.name]).fits for p in b.people):
            return score
    raise AssertionError("doing nothing always fits")


@pytest.mark.parametrize("seed", range(60))
def test_same_answer_as_trying_everything(seed):
    b = random_book(random.Random(seed))
    assert list(choose(b, Choices()).score[:6]) == pytest.approx(best(b))
