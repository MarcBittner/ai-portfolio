import datetime as dt

import pytest

from trendshelf import rules

MONDAY = dt.date(2027, 1, 4)
LIMITS = rules.Limits(people=40, growth=1.5, season=1.5, search=1.5, sales=1.1)


def weeks(n, lag_days, **columns):
    """n weekly figures, the newest one the last that had arrived on MONDAY."""
    newest = MONDAY - dt.timedelta(days=lag_days + (MONDAY - dt.timedelta(days=lag_days)).weekday())
    out = []
    for i in range(n):
        week = newest - dt.timedelta(weeks=n - 1 - i)
        row = {"week": week, "arrived": week + dt.timedelta(days=lag_days)}
        row.update({k: v[i] for k, v in columns.items()})
        out.append(row)
    return out


def posts(people, last_year, site=None, site_last_year=None):
    return weeks(8, 7, people=people, site=site or [1000] * 8, ly_people=last_year,
                 ly_site=site_last_year or [1000] * 8)


RISING = [30, 30, 30, 30, 90, 100, 110, 120]
FLAT_YEAR = [20] * 8


def test_growth_is_measured_against_the_whole_site():
    up = rules.measure(MONDAY, posts(RISING, FLAT_YEAR), [], [])
    assert rules.passes(up, 1, LIMITS)
    # The site itself grew as fast, so nothing happened.
    tide = rules.measure(MONDAY, posts(RISING, FLAT_YEAR, site=[300] * 4 + [1000] * 4), [], [])
    assert not rules.passes(tide, 1, LIMITS)


def test_an_autumn_habit_is_no_discovery():
    habit = rules.measure(MONDAY, posts(RISING, RISING), [], [])
    assert habit["season"] == pytest.approx(1.0)
    assert not rules.passes(habit, 1, LIMITS)


def test_search_uses_the_ratio_to_the_word_in_the_same_request():
    search = weeks(8, 7, trend=[40] * 4 + [40] * 4, word=[80] * 4 + [20] * 4)
    got = rules.measure(MONDAY, posts(RISING, FLAT_YEAR), search, [])
    assert got["search_growth"] == pytest.approx(4.0)


def test_zero_means_too_few_to_show_not_none():
    search = weeks(8, 7, trend=[10, 10, 10, 10, 30, 0, 30, 30], word=[20] * 8)
    got = rules.measure(MONDAY, posts(RISING, FLAT_YEAR), search, [])
    assert got["search_growth"] == pytest.approx(3.0)
    hidden = weeks(8, 7, trend=[0] * 6 + [30, 30], word=[20] * 8)
    got = rules.measure(MONDAY, posts(RISING, FLAT_YEAR), hidden, [])
    assert got["search_growth"] is None and not rules.passes(got, 2, LIMITS)


def test_each_level_asks_for_one_more_kind_of_proof():
    up = posts(RISING, FLAT_YEAR)
    search = weeks(8, 7, trend=[10] * 4 + [30] * 4, word=[20] * 8)
    sales = weeks(8, 16, units=[5] * 4 + [7] * 4)
    only_posts = rules.measure(MONDAY, up, [], [])
    searched = rules.measure(MONDAY, up, search, [])
    sold = rules.measure(MONDAY, up, search, sales)
    assert [rules.passes(only_posts, n, LIMITS) for n in (1, 2, 3)] == [True, False, False]
    assert [rules.passes(searched, n, LIMITS) for n in (1, 2, 3)] == [True, True, False]
    assert all(rules.passes(sold, n, LIMITS) for n in (1, 2, 3))


def test_a_figure_from_the_future_is_refused():
    rows = posts(RISING, FLAT_YEAR)
    late = dict(rows[-1], week=rows[-1]["week"] + dt.timedelta(weeks=1),
                arrived=MONDAY + dt.timedelta(days=7), people=5000)
    with pytest.raises(rules.FutureFigure):
        rules.measure(MONDAY, rows + [late], [], [])
    seen = rules.as_known(rows + [late], MONDAY)
    assert rules.measure(MONDAY, seen, [], []) == rules.measure(MONDAY, rows, [], [])
