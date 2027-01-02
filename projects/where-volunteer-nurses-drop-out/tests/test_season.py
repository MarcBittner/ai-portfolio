import pytest
from conftest import DATA, SETS

from nursedrop import count, load, replay


@pytest.mark.parametrize("name", SETS)
def test_nothing_is_last_season_and_sure_never_above_up_to(name):
    season = count.count(load.season(DATA / name))
    last = sum(p.outcome == "ready" for p in season.people)
    for change in replay.CHANGES:
        sure, upto = season.ready_numbers(change)
        assert last <= sure <= upto
        if change == "nothing":
            assert sure == upto == last


@pytest.mark.parametrize("name", SETS)
def test_the_choices_really_differ(name):
    season = count.count(load.season(DATA / name))
    last = season.ready_numbers("nothing")[0]
    gain = {c: season.ready_numbers(c)[0] - last for c in replay.CHANGES if c != "nothing"}
    assert gain["check-first"] > gain["one-form"] > gain["weeks-first"] >= 0
    price = {c: season.price(c)["hours"] for c in gain}
    assert price["check-first"] == max(price.values())
    offices = season.gain_by_office("one-form")
    assert offices["UK"] >= 3 * max(offices["US"], offices["NL"], 1)
    looks = {c: season.reports.could_win(c) for c in gain}
    assert looks["weeks-first"] == max(looks.values())


@pytest.mark.parametrize("name", SETS)
def test_office_reports_point_somewhere_else(name):
    season = count.count(load.season(DATA / name))
    assert season.worst_step() == 3
    assert season.reports.worst_step() == 2
