"""Cases worked out by hand on paper; the arithmetic stands beside each one."""
import math

import numpy as np
import pytest

from latelabel.delay import filed_share, share_variance, speed_test

A = np.array


def test_filed_share_when_everything_has_finished():
    # Delays 1, 1, 2, 3, all old enough: 2 of 4 filed by day 1, 3 of 4 by day 2.
    share = filed_share(A([1, 1, 2, 3]), A([9, 9, 9, 9]), window=3)
    assert share.tolist() == pytest.approx([0, 0.5, 0.75, 1])


def test_filed_share_does_not_trust_young_rows_to_look_slow():
    # Four old rows filed on days 1, 2, 3, 3 and two rows of age 1 filed on day 1.
    # Day 3: 2 of 4 old rows, so share(2) = 1/2. Day 2: 1 of the 2 left, so share(1) = 1/4.
    # Counting everything seen would say 3 of 6 by day 1.
    share = filed_share(A([1, 2, 3, 3, 1, 1]), A([3, 3, 3, 3, 1, 1]), window=3)
    assert share.tolist() == pytest.approx([0, 0.25, 0.5, 1])


def test_variance_of_the_share():
    # g/(n(1-g)): day 3 has 1 of 4 = 0.25/(4*0.75) = 1/12; day 2 has 1 of 3 = (1/3)/(3*2/3) = 1/6.
    var = share_variance(A([1, 1, 2, 3]), A([9, 9, 9, 9]), window=3)
    assert var[3] == 0
    assert var[2] == pytest.approx(1 / 12)
    assert var[1] == pytest.approx(1 / 12 + 1 / 6)


def test_speed_test_by_hand():
    # Before: 1, 2, 3. Recent: 1, 1, 1. Day 3: expected 0.5, var 0.25. Day 2: expected 0.6, var 0.24. Day 1: 3, var 0.
    z = speed_test(A([1, 2, 3, 1, 1, 1]), A([5] * 6), A([False] * 3 + [True] * 3), window=3)
    assert z == pytest.approx((3 - 4.1) / math.sqrt(0.49))


def test_speed_test_has_nothing_to_say_without_recent_rows():
    assert speed_test(A([1, 2, 3]), A([5, 5, 5]), A([False] * 3), window=3) == 0
