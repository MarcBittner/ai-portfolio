"""The shop's plan: assembly on the benches, then one robot at a time on the test stand.

All robots take the same time, so serving them in the order their motor sets arrive gives the earliest
last day; the second program in the tests checks this against a solver.
"""

from typing import NamedTuple


class Slot(NamedTuple):
    bench: int
    start: int
    test_day: int


def plan(releases, bench_free, stand_closed=(), assembly=2, test=1):
    """One slot per robot, in the order of `releases` (the day each robot's motor set can be used)."""
    free = list(bench_free)
    assembled = {}
    for robot in sorted(range(len(releases)), key=lambda r: releases[r]):
        bench = min(range(len(free)), key=lambda b: max(free[b], releases[robot]))
        start = max(free[bench], releases[robot])
        free[bench] = start + assembly
        assembled[robot] = (bench, start)
    slots = {}
    stand_free = 0
    closed = set(stand_closed)
    for robot, (bench, start) in sorted(assembled.items(), key=lambda item: (item[1][1], item[0])):
        day = max(stand_free, start + assembly)
        while any(day + d in closed for d in range(test)):
            day += 1
        stand_free = day + test
        slots[robot] = Slot(bench, start, day)
    return [slots[r] for r in range(len(releases))]


def ready_day(slots, test=1):
    """The first day on which every robot has left the test stand."""
    return max(s.test_day for s in slots) + test
