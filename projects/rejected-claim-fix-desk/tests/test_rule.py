"""Enough proof before a kind goes alone."""

import math

import pytest

from claimfix.stats import clean_cases_needed, upper_limit


def binom_cdf(k, n, p):
    return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(k + 1))


# One-sided 95 percent Clopper-Pearson upper limits as printed in binomial tables.
@pytest.mark.parametrize("k,n,limit", [(0, 10, 0.2589), (1, 10, 0.3942), (1, 20, 0.2161), (2, 20, 0.2826),
                                       (0, 30, 0.0950), (5, 10, 0.7776)])
def test_upper_limit_matches_table(k, n, limit):
    assert upper_limit(k, n) == pytest.approx(limit, abs=5e-5)


@pytest.mark.parametrize("k,n", [(0, 14), (3, 412), (19, 520), (300, 301)])
def test_upper_limit_leaves_five_percent(k, n):
    assert binom_cdf(k, n, upper_limit(k, n)) == pytest.approx(0.05, abs=1e-6)


def test_all_wrong():
    assert upper_limit(5, 5) == 1.0


def test_zero_of_fourteen_is_no_proof():
    assert 0.19 < upper_limit(0, 14) < 0.2


def test_clean_cases_needed():
    assert clean_cases_needed(0, 0) == 149
    assert clean_cases_needed(0, 64) == 85
    assert upper_limit(0, 149) < 0.02 <= upper_limit(0, 148)


def test_upper_limit_matches_the_handbook_example():
    # 4 defects in 20: the 90 percent two-sided exact interval ends at 0.400, which is the one-sided 95 percent limit.
    assert upper_limit(4, 20) == pytest.approx(0.401, abs=1e-3)
