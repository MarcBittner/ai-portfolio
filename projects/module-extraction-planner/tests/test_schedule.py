"""Two engineers, two engineer-weeks a week. Filing: 4 weeks of work, due week 2. Portal: 4, due week 4."""
from time import perf_counter

from extraction.plan import Team
from extraction.schedule import Item, finish_weeks, fit

TEAM = Team(engineers=2, focus=1)
FILING = Item("Filing", 4, 2, 2, True)
PORTAL = Item("Portal", 4, 2, 4, False)


def test_work_flows_down_the_priority_list():
    assert finish_weeks([FILING, PORTAL], TEAM) == {"Filing": 2, "Portal": 4}


def test_an_engineer_away_costs_a_week():
    team = Team(engineers=2, focus=1, away=[{"week": 1, "engineers": 1}])
    assert finish_weeks([FILING, PORTAL], team) == {"Filing": 3, "Portal": 5}


def test_the_cut_goes_behind_the_fixed_date_and_the_movable_one_pays():
    r = fit([FILING, PORTAL], Item("cut", 2, 1, None, False), TEAM, horizon=4)
    assert r.fits and r.finish == 4 and r.after_item == "Filing"
    assert r.slips == {"Portal": 1}


def test_no_room_when_both_dates_are_fixed():
    fixed = Item("Portal", 4, 2, 4, True)
    r = fit([FILING, fixed], Item("cut", 2, 1, None, False), TEAM, horizon=4)
    assert not r.fits and r.blocked_by == ["Portal"]


def test_too_large_even_at_the_top_of_the_list():
    r = fit([PORTAL], Item("cut", 5, 1, None, False), TEAM, horizon=4)
    assert not r.fits and r.blocked_by == [] and r.finish == 5


def test_a_date_already_lost_must_not_get_later():
    late = Item("Filing", 6, 2, 2, True)
    assert fit([late], Item("cut", 1, 1, None, False), TEAM, horizon=4).after_item == "Filing"


def test_a_team_with_nobody_never_finishes():
    assert finish_weeks([FILING], Team(engineers=0, focus=1)) == {"Filing": None}


def test_tenths_add_up_exactly():
    # 0.7 a week for one person: 2.1 engineer-weeks end in week 3, not in week 4.
    assert finish_weeks([Item("a", 2.1, 1, 3, True)], Team(engineers=1, focus=0.7)) == {"a": 3}


def test_the_largest_roadmap_is_placed_quickly():
    items = [Item(f"r{i}", 20.05, 1, 50, False) for i in range(40)]
    start = perf_counter()
    fit(items, Item("cut", 9.35, 2, None, False), Team(engineers=6, focus=0.7), horizon=12)
    assert perf_counter() - start < 0.25
