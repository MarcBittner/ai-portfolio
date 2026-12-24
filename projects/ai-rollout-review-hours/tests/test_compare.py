"""The like-for-like comparison, against figures worked out by hand."""
import random
from datetime import date, timedelta

import pytest

from rollout.compare import compare
from rollout.intake import Change

AS_OF = date(2026, 3, 2)


def changes(risk, lines, ai, n, failed, merged=AS_OF - timedelta(days=30)):
    return [Change(id=f"{risk}{lines}{ai}{i}{merged}", team="T", area="a", risk=risk, author="x", reviewer="y", ai=ai,
                   lines=lines, review_minutes=60, merged=merged, failed=i < failed, cycle_hours=None)
            for i in range(n)]


# Low risk:  AI 8 of 80 (10%), by hand 1 of 20 (5%).   Weight 80*20/100 = 16, gap  5 points.
# High risk: AI 6 of 20 (30%), by hand 16 of 80 (20%). Weight 20*80/100 = 16, gap 10 points.
MIXED = (changes("low", 50, True, 80, 8) + changes("low", 50, False, 20, 1)
         + changes("high", 50, True, 20, 6) + changes("high", 50, False, 80, 16))


def test_raw_rate_points_the_wrong_way():
    c = compare(MIXED, AS_OF)
    assert (c.raw_ai, c.raw_hand, c.raw_gap) == (14.0, 17.0, -3.0)
    assert c.gap == 7.5


def test_interval_matches_the_hand_calculation():
    # Adjusted rates 9/82, 2/22, 7/22, 17/82 give variances .0011916 .0037566 .0098610 .0020041.
    # 0.25 * their sum = .0042033, root .064833, times 1.645 = 10.7 points.
    c = compare(MIXED, AS_OF)
    assert (c.low, c.high) == (-3.2, 18.2)


def test_changes_younger_than_the_failure_window_are_left_out():
    young = changes("low", 50, True, 40, 40, merged=AS_OF - timedelta(days=13))
    old_enough = changes("low", 50, True, 1, 1, merged=AS_OF - timedelta(days=14))
    assert compare(MIXED + young, AS_OF).gap == 7.5
    assert compare(MIXED + young, AS_OF).too_young == 40
    assert compare(MIXED + old_enough, AS_OF).ai_matched == 101


def test_cells_with_one_side_only_count_as_unmatched():
    c = compare(MIXED + changes("high", 900, True, 25, 9), AS_OF)
    assert (c.gap, c.ai_matched, c.ai_unmatched) == (7.5, 100, 25)


def test_no_common_ground_gives_no_gap():
    c = compare(changes("low", 50, True, 50, 1) + changes("high", 50, False, 50, 9), AS_OF)
    assert c.gap is None and c.low is None and c.ai_matched == 0


def test_no_failures_at_all_is_not_proof():
    c = compare(changes("low", 50, True, 12, 0) + changes("low", 50, False, 12, 0), AS_OF)
    assert c.gap == 0 and c.high > 10


@pytest.mark.parametrize("seed", [1, 2])
def test_equal_teams_are_rarely_called_worse(seed):
    rng = random.Random(seed)
    cells = [("low", 50, 70, 40, .03), ("low", 200, 40, 40, .06), ("high", 50, 20, 40, .10), ("high", 600, 10, 30, .20)]
    wrong = 0
    for _ in range(600):
        rows = []
        for risk, lines, n_ai, n_hand, p in cells:
            for ai, n in ((True, n_ai), (False, n_hand)):
                rows += changes(risk, lines, ai, n, sum(rng.random() < p for _ in range(n)))
        wrong += compare(rows, AS_OF).low > 0
    assert wrong / 600 < 0.07
