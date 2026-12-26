import math

import pytest

from seedgate import rules
from seedgate.rules import judge


def spread(mean, sd, n):
    """n losses with exactly this mean and sample deviation."""
    k = sd * math.sqrt((n - 1) / n)
    return [mean + (k if i % 2 else -k) for i in range(n)]


def run(losses, allowed=3.0, cells=20, **kw):
    return judge([90.0] * len(losses), [90.0 - x for x in losses], allowed, cells, **kw)


def test_bounds_match_a_t_table():
    # 7 degrees of freedom: t(0.998) = 4.207, t(0.9995) = 5.408. The mean's error is 1/sqrt(8).
    # Skew is taken as 2 at least: 2 * (1 + 2 * 4.207^2) / (6 * 8) = 1.517 on top.
    mean, low, high = rules.bounds(spread(1.0, 1.0, 8), cells=20)
    assert mean == pytest.approx(1.0)
    assert high == pytest.approx(1 + 4.207 / math.sqrt(8) + 1.517, abs=2e-3)
    assert low == pytest.approx(1 - 5.408 / math.sqrt(8), abs=1e-3)


def test_a_few_large_losses_raise_the_upper_limit():
    even = spread(1.0, 4.0, 32)
    lopsided = [0.0] * 30 + [16.0, 16.0]  # mean 1, sample deviation 3.94
    assert rules.bounds(lopsided, 20)[2] > rules.bounds(even, 20)[2]


def test_small_loss_passes_after_one_round():
    assert run(spread(1.0, 0.5, 8)).state == "pass"  # at most 1 + 0.5 * 3.004 = 2.50, limit 3


def test_large_loss_blocks_after_one_round():
    v = run(spread(6.0, 1.0, 8))  # at least 4.09
    assert (v.state, v.reason) == ("block", "quality")


def test_loss_near_the_limit_asks_for_more_seeds_then_for_a_person():
    v = run(spread(2.5, 2.0, 8))
    assert (v.state, v.reason) == ("more", "seeds")
    assert run(spread(2.5, 0.5, 32)).state == "pass"
    v = run(spread(2.9, 4.0, 128))
    assert (v.state, v.reason) == ("more", "limit")


def test_the_gate_waits_where_a_plain_t_test_would_wave_it_through():
    # Seven pictures lose nothing and one loses 6: mean 0.75. More such pictures may be coming.
    assert run([0.0] * 7 + [6.0]).state == "more"


def test_same_numbers_block_or_wait_depending_on_how_many_cells_are_judged():
    losses = spread(5.0, 1.5, 8)
    assert run(losses, cells=1).state == "block"  # t(0.99): at least 3.41
    assert run(losses, cells=20).state == "more"  # t(0.9995): at least 2.13


def test_one_broken_picture_that_breaks_again_blocks_even_if_the_rest_is_perfect():
    new = [90.0] * 7 + [None]
    v = judge([90.0] * 8, new, 3.0, 20, broken_again=[False] * 7 + [True])
    assert (v.state, v.reason, v.broken) == ("block", "broken", 1)


def test_a_break_that_does_not_repeat_is_not_blamed_on_the_change():
    new = [90.0] * 15 + [None]
    v = judge([90.0] * 16, new, 3.0, 20, broken_again=[False] * 16)
    assert (v.state, v.broken) == ("pass", 0)


def test_a_seed_the_old_version_also_breaks_is_not_the_changes_fault():
    v = judge([None] + [90.0] * 15, [None] + [90.0] * 15, 3.0, 20)
    assert (v.state, v.broken) == ("pass", 0)


def test_whole_pictures_with_no_range_left_block():
    v = run([0.0] * 8, range_used=0.93)
    assert (v.state, v.reason) == ("block", "range")
    assert run([0.0] * 8, range_used=0.4).state == "pass"


def test_too_few_seeds_never_decide():
    assert run([0.0] * 7).state == "more"
    assert judge([], [], 3.0, 1).state == "more"
    assert judge([None] * 8, [None] * 8, 3.0, 1).state == "more"


def test_rounds():
    assert [rules.next_round(n) for n in (0, 8, 12, 64, 128)] == [8, 16, 16, 128, None]
    assert rules.overall(["pass", "more", "block"]) == "block"
    assert rules.overall(["pass", "more"]) == "more"
    assert rules.overall(["pass"]) == "pass"
