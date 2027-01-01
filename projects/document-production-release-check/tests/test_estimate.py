"""The share of relevant documents found: the order's formula and an honest range."""

import numpy as np
import pytest

from sendcheck import estimate


def test_the_formula_of_the_order():
    parts = [(3000, 500, 400), (6000, 500, 20), (5000, 2000, 100)]
    found, wrong, unread = 3000 * 400 / 500, 6000 * 20 / 500, 5000 * 100 / 2000
    assert estimate.share(parts) == pytest.approx(found / (found + wrong + unread))


def test_a_part_smaller_than_its_sample_is_taken_whole():
    e = estimate.estimate([(300, 300, 270), (6000, 500, 20), (5000, 2000, 100)])
    assert e.low <= e.share <= e.high


def test_the_range_holds_the_truth_about_as_often_as_it_claims():
    sizes, rates, samples = (3500, 3000, 7500), (0.62, 0.06, 0.035), (500, 500, 2000)
    relevant = [round(n * p) for n, p in zip(sizes, rates)]
    truth = relevant[0] / sum(relevant)
    rng = np.random.default_rng(1)
    held = 0
    for _ in range(1000):
        parts = [(n, s, int(rng.hypergeometric(k, n - k, s))) for n, k, s in zip(sizes, relevant, samples)]
        e = estimate.estimate(parts, draws=2000)
        held += e.low <= truth <= e.high
    assert 0.93 <= held / 1000 <= 0.97, held
