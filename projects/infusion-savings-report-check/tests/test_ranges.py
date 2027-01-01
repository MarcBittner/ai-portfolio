import numpy as np

from infusionsave import ranges


def test_delay_curve_counts_bills_that_are_not_here_yet():
    # Half of all bills take 10 days, half take 100. A third of the infusions are too recent for the slow ones.
    lags, seen_for = [], []
    for age in (400, 400, 20):
        for lag in (10, 100):
            if lag <= age:
                lags.append(lag)
                seen_for.append(age)
    share = ranges.still_to_come(np.array(lags), np.array(seen_for))
    assert abs(share[10] - 0.5) < 1e-9  # the naive mean of the bills that came would say 0.4
    assert share[100] == 0


def test_chance_of_a_hospital_bill_is_one_line_of_arithmetic():
    # 8% of finished infusions were hospital, 86% center, 6% never billed.
    # At this age half of hospital bills and a tenth of center bills are still to come.
    hospital, center = ranges.chance_open(h=0.08, c=0.86, m=0.06, s_h=0.5, s_c=0.1)
    assert abs(hospital - (0.08 * 0.5) / (0.08 * 0.5 + 0.86 * 0.1 + 0.06)) < 1e-12
    assert abs(center - (0.86 * 0.1) / (0.08 * 0.5 + 0.86 * 0.1 + 0.06)) < 1e-12


def test_range_draws_whole_members_and_repeats():
    saved = np.array([1000.0, 10.0, 10.0, 10.0])
    extra = np.zeros((4, 500))
    low, high = ranges.member_range(saved, extra, seed=1)
    assert low < 100 and high > 2000  # one member carries the money, so leaving them out or doubling them shows
    assert (low, high) == ranges.member_range(saved, extra, seed=1)
