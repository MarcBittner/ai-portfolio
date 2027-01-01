import random

from nextdollar import stats

DS = [1000, 1200, 900, 1100, 950, 1050, 1000, 1300, 800, 1000]


def test_exact_return_gives_a_point_range():
    est = stats.estimate([d * 0.01 for d in DS], DS)
    assert round(est.point, 6) == round(est.low, 6) == round(est.high, 6) == 0.01


def test_range_ends_are_where_coin_luck_stops():
    rng = random.Random(1)
    dr = [0.01 * d + rng.gauss(0, 4) for d in DS]
    est = stats.estimate(dr, DS)
    assert est.low < est.point < est.high
    for inside in (est.low + 1e-7, est.point, est.high - 1e-7):
        assert stats.p_value(inside, dr, DS) > 0.05
    for outside in (est.low - 1e-5, est.high + 1e-5):
        assert stats.p_value(outside, dr, DS) <= 0.05


def test_works_when_spend_was_taken_away():
    est = stats.estimate([-0.01 * d for d in DS], [-d for d in DS])
    assert round(est.point, 6) == 0.01


def test_noise_alone_is_not_shown_to_add_anything():
    est = stats.estimate([5, -6, 4, -3, 2, -4, 6, -5, 1, -1], DS)
    assert not est.shown


def test_the_range_holds_the_truth_about_95_times_in_100():
    held, tried = stats.coverage(500, seed=7)
    assert tried == 500 and 460 <= held <= 490
