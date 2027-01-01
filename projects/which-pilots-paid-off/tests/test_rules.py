import numpy as np
import pytest

from paidoff import maths, model


def pilot(with_before, with_after, without_before, without_after, weeks=12, noise=0.0, slope_with=0.0, seed=1):
    """Rows of 4 + 8 sites, 24 weeks each."""
    rng = np.random.default_rng(seed)
    rows = rng.normal(0.0, noise, (12, 2 * weeks))
    rows[:4, :weeks] += with_before + slope_with * np.arange(weeks)
    rows[:4, weeks:] += with_after + slope_with * weeks
    rows[4:, :weeks] += without_before
    rows[4:, weeks:] += without_after
    return rows


def test_the_same_trend_in_both_groups_gives_no_effect():
    m = maths.measure(pilot(50, 40, 60, 50, noise=1.0, seed=3), with_sites=4, better="lower")
    assert abs(m.effect) < 1.0 and m.low < 0 < m.high
    assert m.before_after == pytest.approx(10, abs=1)  # what before-against-after would claim


def test_the_range_uses_the_few_sites_not_the_many_weeks():
    rows = pilot(50, 40, 50, 50)
    rows[:4, 12:] += np.array([-6, -2, 2, 6])[:, None]
    m = maths.measure(rows, with_sites=4, better="lower")
    se = np.std([-16, -12, -8, -4], ddof=1) / 2
    assert m.se == pytest.approx(se)
    assert m.high - m.effect == pytest.approx(3.182 * se, rel=0.01)  # t with 3 degrees of freedom


def test_groups_that_ran_apart_before_cannot_tell():
    m = maths.measure(pilot(50, 40, 50, 50, noise=0.5, slope_with=-0.8), with_sites=4, better="lower")
    assert not m.can_tell


def test_no_changed_plan_gives_no_money_whatever_the_accuracy():
    for through in ("changed", "measure"):
        got = model.money(improvement=20.0, volume=1e6, worth=50.0, cost=0.0, through=through,
                          changed_share=0.0, named_hours=None, hours_per_unit=None)
        assert got.value == 0


def test_hours_without_a_named_post_give_no_money():
    got = model.money(improvement=6.0, volume=170_000, worth=44.0, cost=0.0, through="measure",
                      changed_share=0.8, named_hours=0, hours_per_unit=1 / 60)
    assert got.value == 0 and got.hours == pytest.approx(17_000)


def test_hours_count_only_up_to_the_named_ones():
    got = model.money(improvement=6.0, volume=170_000, worth=40.0, cost=0.0, through="measure",
                      changed_share=0.8, named_hours=5_000, hours_per_unit=1 / 60)
    assert got.value == 200_000 and got.hours == pytest.approx(17_000)


def test_a_noisier_pilot_is_pulled_further_to_the_middle():
    y = np.array([20.0, 20.0, 2.0, 4.0, 6.0, 8.0, 3.0, 5.0])
    se = np.array([1.0, 8.0, 2.0, 2.0, 2.0, 2.0, 2.0, 2.0])
    draws = model.correct(y, se, seed=7)
    clean, noisy = draws.mean(axis=0)[:2]
    assert 20 - clean < 20 - noisy
    assert draws.shape == (4000, 8)
