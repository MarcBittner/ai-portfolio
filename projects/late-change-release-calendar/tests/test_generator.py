import json
import random
from datetime import timedelta
from itertools import product

from relcal.checker import check
from relcal.dates import add_workdays, in_window, night_allowed, workday_on_or_after
from relcal.generator import PER_KIND, calendars, comparison, draw
from relcal.manual import settle
from relcal.model import SAMPLE
from relcal.planner import Placement, Result, plan, score


def test_the_stored_figures_are_the_ones_the_code_gives():
    stored = json.loads((SAMPLE / "comparison.json").read_text())
    assert comparison() == stored
    for totals in stored["kinds"].values():
        assert totals["calendars"] == PER_KIND and totals["broken"] == 0


def test_both_ways_give_calendars_that_keep_the_rules():
    for group in calendars(per_kind=10, seed=7).values():
        for cal in group:
            assert check(cal, plan(cal)) == []
            assert check(cal, Result(placements=settle(cal))) == []


def _nights(cal, release, first, count):
    day = first
    while count:
        client = cal.clients[release.client]
        if in_window(client, day) and night_allowed(client, day, cal.holidays):
            count -= 1
            yield day
        day += timedelta(days=1)


def _every_delayed_calendar(cal, releases):
    """All orders, and for each release also later test starts and later nights than the earliest."""
    from itertools import permutations

    one = timedelta(days=1)
    for order in permutations(releases):
        for delays in product(product((0, 1, 3), (0, 1)), repeat=len(order)):
            placed, free = {}, cal.today
            for release, (wait, later) in zip(order, delays, strict=True):
                if not all(k in placed for k in release.waits_for):
                    break
                start = workday_on_or_after(
                    max([release.ready, free] + [placed[k].go + one for k in release.waits_for]), cal.holidays)
                for _ in range(wait):
                    start = workday_on_or_after(start + one, cal.holidays)
                end = add_workdays(start, release.test_days, cal.holidays)
                earliest = max([end + one, release.old_date] + [placed[k].go + one for k in release.waits_for])
                go = list(_nights(cal, release, earliest, later + 1))[-1]
                placed[release.key], free = Placement(go=go, start=start, end=end), end + one
            else:
                yield placed


def test_placing_each_release_as_early_as_allowed_loses_nothing():
    """A later start or a later night never improves any of the three rules, tried on three releases at a time."""
    from dataclasses import replace

    rng = random.Random(3)
    for _ in range(12):
        cal, weeks = draw(rng)
        kept = cal.releases[:3]
        cal = replace(cal, releases=kept).late(weeks)
        best = score(cal, plan(cal).placements)
        assert best == min(score(cal, placed) for placed in _every_delayed_calendar(cal, cal.releases))
