import random
from math import comb

import pytest

from auditodds.odds import none_drawn, outcome, sample_size


def test_odds_worked_out_by_hand():
    # 10 records, 2 failures, sample of 3: none in 56 of 120, exactly one in 2 * 28 = 56 of 120.
    assert none_drawn(10, 2, 3) == pytest.approx(56 / 120)
    o = outcome(10, 2, 3)
    # Second sample: 3 of the 7 left, 1 failure among them: missed with 4/7.
    assert o.noted == pytest.approx(56 / 120 * 4 / 7)
    assert o.clean + o.noted + o.fails == pytest.approx(1)


def test_no_failures_means_a_clean_test_and_all_failures_a_failed_one():
    assert (outcome(400, 0, 25).clean, outcome(400, 0, 25).fails) == (1, 0)
    assert outcome(8, 8, 5).fails == 1
    assert outcome(0, 0, 0).clean == 1


def test_a_single_failure_can_only_be_noted():
    o = outcome(100, 1, 10)
    assert (o.clean, o.noted, o.fails) == (pytest.approx(0.9), pytest.approx(0.1), pytest.approx(0))


def test_formula_agrees_with_drawing_samples():
    rng = random.Random(5)
    records = [True] * 12 + [False] * 288
    seen = {"clean": 0, "noted": 0, "fails": 0}
    for _ in range(20_000):
        drawn = rng.sample(records, 50)
        first, second = sum(drawn[:25]), sum(drawn[25:])
        seen["clean" if first == 0 else "noted" if first == 1 and second == 0 else "fails"] += 1
    o = outcome(300, 12, 25)
    for k, v in seen.items():
        assert v / 20_000 == pytest.approx(getattr(o, k), abs=0.012)


@pytest.mark.parametrize("n,size", [(3, 3), (40, 5), (51, 6), (249, 25), (250, 25), (5000, 25)])
def test_sample_size(n, size):
    assert sample_size(n, 25) == size
    assert comb(n, size) > 0


def test_a_failure_stays_when_no_record_is_left_for_a_second_sample():
    assert (outcome(1, 1, 1).noted, outcome(1, 1, 1).fails) == (0, 1)
    assert outcome(4, 1, 4).fails == 1
