import numpy as np
import pytest
from test_monitor import RECENT_START, SET, make

from latelabel.train import RECIPES, compare, fit, loss, outcome


def test_loss_by_hand():
    # Risk 0.4, half of the outcomes due by now: seen has chance 0.2, not seen has chance 0.8.
    got = loss(np.array([1, 0]), np.array([0.4, 0.4]), np.array([0.5, 0.5]))
    assert got.tolist() == pytest.approx([-np.log(0.2), -np.log(0.8)])


def test_fit_undoes_late_filing():
    # True risk 0.4 everywhere, only half of it visible. Ignoring that learns 0.2.
    y = np.tile([1, 0, 0, 0, 0], 2000)
    base, none = np.zeros(len(y)), np.zeros((len(y), 0))
    aware = fit(base, none, y, np.full(len(y), 0.5))
    blind = fit(base, none, y, np.ones(len(y)))
    assert 1 / (1 + np.exp(-aware[0])) == pytest.approx(0.4, abs=0.01)
    assert 1 / (1 + np.exp(-blind[0])) == pytest.approx(0.2, abs=0.01)


def moved():
    return make(rate=lambda s, d: 0.28 if s and d >= RECENT_START else 0.1)


def test_labels_as_they_stand_favour_the_wrong_model_and_the_correction_finds_it():
    rows = {r["id"]: r for r in compare(moved(), SET)["rows"]}
    assert set(rows) == {r[0] for r in RECIPES}
    assert rows["newest"]["loss_plain"] < rows["corrected"]["loss_plain"]
    assert rows["corrected"]["loss_corrected"] < rows["newest"]["loss_corrected"]


def test_pick_is_the_corrected_retrain_when_one_segment_moved():
    c = compare(moved(), SET)
    assert c["pick"] == "corrected"
    assert next(r for r in c["rows"] if r["id"] == "newest")["fails"]


def test_live_model_stays_when_nothing_moved():
    c = compare(make(), SET)
    assert c["pick"] == "live"


def test_comparison_does_not_look_past_today():
    log = moved()
    before = compare(log, SET)
    log.delay[(log.delay >= 0) & (log.day + log.delay > SET.as_of)] = -1
    assert compare(log, SET) == before


def test_no_release_while_filing_speed_has_changed():
    fast = make(delay=lambda n, d, rng: np.where(d >= RECENT_START, rng.integers(1, 9, n), rng.integers(1, 31, n)))
    c = compare(fast, SET)
    assert c["pick"] is None
    assert "speed" in c["note"]


def test_outcome_costs_by_hand():
    # Checked at a chance of 10% (30 / 300). Scores 0.05, 0.2, 0.2; outcomes 1, 1, 0: two checks, one missed.
    got = outcome(np.array([0.05, 0.2, 0.2]), np.array([True, True, False]), check_cost=30, miss_cost=300)
    assert got == {"predicted": pytest.approx(0.45), "checked": 2, "missed": 1, "cost": 360}
