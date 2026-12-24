import numpy as np
import pytest

from replaygate import evaluate as ev


def test_same_approval_share_takes_the_lowest_scores():
    assert list(ev.approve(np.array([.9, .1, .5, .3]), 0.75)) == [False, True, True, True]


def test_tied_scores_are_settled_by_order_not_by_chance():
    assert list(ev.approve(np.array([.2, .2, .2, .2]), 0.5)) == [True, True, False, False]


def test_a_holdout_order_speaks_for_the_declined_orders_like_it():
    """Approved fraud of $100 counts once. A $50 fraud let through 1 time in 10 counts ten times. The declined
    order has no outcome and counts nothing. 100 + 500 = 600."""
    amount = np.array([100., 50., 80., 70.])
    fraud = np.array([1, 1, 0, 1])
    live = np.array(["approved", "holdout", "approved", "declined"])
    w = ev.weights(live, holdout_rate=0.1)
    assert list(w) == [1, 10, 1, 0]
    assert list(ev.loss_rows(np.array([True] * 4), amount, fraud, w)) == [100, 500, 0, 0]
    assert list(ev.loss_rows(np.array([True, False, True, True]), amount, fraud, w)) == [100, 0, 0, 0]


def test_interval_moves_whole_addresses_not_single_orders():
    """Ten orders of one address are one piece of evidence: the interval must reach zero, ten addresses must not."""
    saved = np.full(10, 100.)
    lo_one, _ = ev.interval(saved, np.zeros(10, int))
    lo_ten, _ = ev.interval(saved, np.arange(10))
    assert lo_one == 0
    assert lo_ten > 300


def test_share_of_chargebacks_already_loaded():
    """Known lags of 10, 20, 30 and 40 days. Orders 25 days old have 2 of 4 in, orders 100 days old all of them."""
    lags = np.array([10, 20, 30, 40])
    assert ev.loaded_share(lags, np.array([25])) == 0.5
    assert ev.loaded_share(lags, np.array([25, 100])) == 0.75


@pytest.mark.parametrize("case, code", [
    (dict(changed=0, loaded=.99, low=500, high=900), "ready"),
    (dict(changed=0, loaded=.99, low=-10, high=900), "unproven"),
    (dict(changed=0, loaded=.99, low=-900, high=-10), "worse"),
    (dict(changed=1, loaded=.99, low=500, high=900), "fix"),
    (dict(changed=1, loaded=.99, low=-10, high=900), "block"),
    (dict(changed=0, loaded=.60, low=500, high=900), "wait"),
    (dict(changed=1, loaded=.60, low=500, high=900), "fix"),
])
def test_verdict(case, code):
    assert ev.verdict(**case) == code


def test_the_holdout_estimate_is_right_on_average():
    """The sample generator knows every outcome, so the estimate can be held against the truth it cannot see."""
    rng = np.random.default_rng(5)
    n = 4000
    amount, fraud = rng.uniform(20, 300, n), rng.random(n) < .3
    declined, chosen = rng.random(n) < .5, rng.random(n) < .7
    truth = (amount * fraud * chosen).sum()
    got = []
    for _ in range(400):
        live = np.where(~declined, "approved", np.where(rng.random(n) < .1, "holdout", "declined"))
        got.append(ev.loss_rows(chosen, amount, fraud & (live != "declined"), ev.weights(live, .1)).sum())
    assert np.mean(got) == pytest.approx(truth, rel=.02)
