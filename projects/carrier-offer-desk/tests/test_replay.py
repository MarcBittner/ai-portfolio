import pytest

from offerdesk.learn import Lane
from offerdesk.replay import Settings, blend, pays_from, replay, verdict

LANE = Lane(rate=2100.0, spread=0.08, avail=(40.0, 12.0), priced=40)


def test_verdict_needs_the_whole_interval_on_one_side():
    assert verdict(30, 10, 0) == "Keep it"
    assert verdict(-30, 10, 0) == "Drop it"
    assert verdict(15, 10, 0) == "No proof"  # 15 - 1.96*10 < 0
    assert verdict(2, 0.4, 3) == "Drop it"  # a sure gain of 2 does not pay an upkeep of 3


def test_blend_by_hand():
    # 10 broken days in 100, half tight and half loose: 0.9*(-10) + 0.05*200 + 0.05*100 = 6
    # error: sqrt((0.9*2)^2 + (0.05*20)^2 + (0.05*20)^2) = sqrt(3.24 + 1 + 1) = 2.289
    gain, err = blend([(-10, 2), (200, 20), (100, 20)], 10)
    assert gain == pytest.approx(6) and err == pytest.approx(2.289, abs=0.001)


def test_the_day_check_pays_on_tight_days_and_more_broken_days_make_it_worth_more():
    few = replay(LANE, Settings(broken_per_100=2, loads=200))
    many = replay(LANE, Settings(broken_per_100=30, loads=200))
    a, b = (next(p for p in r.parts if p.key == "day_check") for r in (few, many))
    assert b.by_day[1].gain > 0 and b.blend.gain > a.blend.gain


def test_misreading_everything_makes_reading_the_reason_worse():
    good = replay(LANE, Settings(misread_pct=0, loads=200))
    bad = replay(LANE, Settings(misread_pct=100, loads=200))
    g, b = (next(p for p in r.parts if p.key == "reason") for r in (good, bad))
    assert b.blend.gain < g.blend.gain


def test_pays_from_by_hand():
    # (1-b)*(-10) + b/2*200 + b/2*0 = -10 + 110 b, above zero from b = 0.0909
    assert pays_from([(-10, 1), (200, 1), (0, 1)], 0) == 10
    assert pays_from([(-10, 1), (200, 1), (0, 1)], 12) == 21  # -10 + 110 b > 12 from b = 0.2
    assert pays_from([(-10, 1), (-5, 1), (-5, 1)], 0) is None
    assert pays_from([(3, 1), (-5, 1), (-5, 1)], 0) == 0


def test_same_settings_same_answer():
    assert replay(LANE, Settings(loads=50)) == replay(LANE, Settings(loads=50))
