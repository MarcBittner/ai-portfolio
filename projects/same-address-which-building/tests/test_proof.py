import pytest

from whichbuilding.proof import upper_end


# Worked by hand: with no mistake the upper end is z²/(n+z²), z = 1.6449, z² = 2.7055.
@pytest.mark.parametrize("n,expected", [(140, 1.9), (60, 4.3), (28, 8.8), (12, 18.4)])
def test_a_clean_record_on_few_cases_still_has_a_high_upper_end(n, expected):
    assert round(upper_end(0, n), 1) == expected


def test_one_mistake_in_sixty_is_already_over_five():
    # p=1/60, z²=2.7055: (p + z²/120 + z*sqrt(p(1-p)/60 + z²/14400)) / (1 + z²/60) = 0.07119
    assert upper_end(1, 60) == pytest.approx(7.12, abs=0.05)


def test_nothing_checked_proves_nothing():
    assert upper_end(0, 0) == 100.0
