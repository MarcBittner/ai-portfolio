"""Planner cases worked out by hand, then checked against trying every schedule."""

import itertools

import numpy as np
import pytest

from offerdesk.plan import plan

PRICES = np.array([100.0, 200.0])


def one(belief, yes, prices, miss, calls, avail=1.0):
    p = plan(np.array([belief]), np.array(yes), np.array(prices, dtype=float), miss, calls, np.array([avail]))
    return p.offers[0].tolist(), float(p.cost[0]), float(p.covered[0])


def test_with_one_call_left_it_pays_up():
    # offer 100: half the carriers say yes, so 0.5*100 + 0.5*400 = 250. offer 200: always yes, 200.
    assert one([1.0], [[0.5, 1.0]], PRICES, 400, 1) == ([200], 200, 1)


def test_with_two_calls_left_it_tries_low_first():
    # 100 first: 0.5*100 + 0.5*200 = 150, better than 200 at once.
    assert one([1.0], [[0.5, 1.0]], PRICES, 400, 2) == ([100, 200], 150, 1)


def test_a_refusal_teaches_it_which_market_it_is_in():
    # Cheap market: 100 always works. Dear market: 100 never works, 200 does. Equal odds.
    # In the dear market 200 works half the time. After one refusal of 100 a second 100 is a wasted call:
    # 100, 200, 200 costs 0.5*100 + 0.5*(0.5*200 + 0.5*(0.5*200 + 0.5*400)) = 50 + 0.5*250 = 175
    # 100, 100, 200 costs 0.5*100 + 0.5*(0.5*200 + 0.5*400) = 200
    offers, cost, covered = one([0.5, 0.5], [[1, 1], [0, 0.5]], PRICES, 400, 3)
    assert offers == [100, 200, 200] and cost == 175 and covered == 0.875


def test_carriers_without_a_truck_make_it_offer_more():
    # Yes rates 0.5 and 1.0, two calls. Every carrier has a truck: 100 first (cost 150).
    # Only half do: last call at 200 costs 0.5*200 + 0.5*400 = 300 (100 there: 0.25*100 + 0.75*400 = 325).
    # First call at 100: 0.25*100 + 0.75*300 = 250. At 200: 0.5*200 + 0.5*300 = 250. Miss cost 401 tips it to 200.
    assert one([1.0], [[0.5, 1.0]], PRICES, 401, 2, 0.5)[0] == [200, 200]


def test_no_calls_left_costs_the_miss():
    assert one([1.0], [[0.5, 1.0]], PRICES, 400, 0) == ([], 400, 0)


@pytest.mark.parametrize("seed", range(40))
def test_matches_trying_every_schedule(seed):
    rng = np.random.default_rng(seed)
    prices = np.linspace(100, 600, 7)
    centres = np.array([200.0, 300.0, 420.0])
    yes = 1 / (1 + np.exp(-(prices[None, :] - centres[:, None]) / rng.uniform(15, 60)))
    belief, avail, miss, calls = rng.dirichlet([1, 1, 1]), rng.uniform(0.5, 1), rng.uniform(500, 1500), 3

    def cost(schedule):
        total, still = 0.0, belief.copy()
        for r in schedule:
            q = avail * yes[:, r]
            total += (still * q).sum() * prices[r]
            still = still * (1 - q)
        return total + still.sum() * miss

    best = min(cost(s) for s in itertools.product(range(7), repeat=calls))
    assert one(belief, yes, prices, miss, calls, avail)[1] == pytest.approx(best, rel=0.002)
