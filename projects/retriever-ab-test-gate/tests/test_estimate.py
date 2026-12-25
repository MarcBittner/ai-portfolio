import numpy as np
import pytest

from retrievalgate import estimate as e


def test_corrected_recall_worked_out_by_hand():
    # Three saves shown with chance 0.5, 0.5 and 0.01 stand for 2, 2 and 100 saves. The list found the first and the last.
    r = e.ratio(np.array([0, 1, 2]), np.array([1, 0, 1]) / [0.5, 0.5, 0.01], 1 / np.array([0.5, 0.5, 0.01]))
    assert r.value == pytest.approx(102 / 104)
    assert e.ratio(np.array([0, 1, 2]), np.array([1, 0, 1]), np.ones(3)).value == pytest.approx(2 / 3)


def test_interval_worked_out_by_hand_and_grouped_by_person():
    # ratio 1/2; leftovers per person +0.5 and -0.5; error = sqrt(2 * (0.25 + 0.25)) / 2 = 0.5
    r = e.ratio(np.array([0, 1]), np.array([1, 0]), np.array([1, 1]))
    assert (r.value, r.error) == (0.5, pytest.approx(0.5))
    # The same two rows copied ten times for the same two people hold no more news.
    many = e.ratio(np.tile([0, 1], 10), np.tile([1, 0], 10), np.ones(20))
    assert many.error == pytest.approx(0.5)


def test_error_matches_a_bootstrap_over_people():
    rng = np.random.default_rng(0)
    person = rng.integers(0, 300, 2000)
    bottom = 1 / rng.uniform(0.02, 0.6, 2000)
    top = bottom * (rng.random(2000) < 0.3 + 0.3 * (person % 2))
    t, b = np.bincount(person, top, 300), np.bincount(person, bottom, 300)
    draws = [t[k].sum() / b[k].sum() for k in rng.integers(0, 300, (4000, 300))]
    assert e.ratio(person, top, bottom).error == pytest.approx(np.std(draws), rel=0.08)


def test_a_cap_limits_the_weight():
    assert e.weights(np.array([0.5, 0.0002]), 200).tolist() == [2, 200]
    assert e.weights(np.array([0.5, 0.0002]), None).tolist() == pytest.approx([2, 5000])


def test_effective_rows():
    assert e.effective_rows(np.ones(50)) == pytest.approx(50)
    assert e.effective_rows(np.array([100.0, 1, 1])) == pytest.approx(102**2 / 10002)


def test_no_saves_in_the_bottom_gives_no_number():
    assert e.ratio(np.array([0]), np.array([1.0]), np.array([0.0])) is None
