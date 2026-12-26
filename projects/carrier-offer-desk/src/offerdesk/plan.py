"""Picks the whole run of offers that costs least on average, given what is not known about today's rate.

With yes or no answers there is only one path on which a next offer is still needed: every earlier one was refused.
So a fixed run of offers, priced over all possible rates at once, already contains what each refusal would teach.
"""

from dataclasses import dataclass

import numpy as np

SWEEPS = 12


@dataclass
class Plan:
    offers: np.ndarray  # [loads, calls]
    cost: np.ndarray  # [loads] expected cost of carrying on, the miss included
    covered: np.ndarray  # [loads] chance that somebody says yes before the calls run out


def plan(belief, yes, prices, miss, calls, avail) -> Plan:
    """belief [loads, rates], yes [rates, prices] chance of a yes from a carrier with a truck, avail [loads]."""
    loads, rates = belief.shape
    if calls <= 0:
        return Plan(np.zeros((loads, 0)), np.full(loads, float(miss)), np.zeros(loads))
    a = avail[:, None]
    pick = np.zeros((loads, calls), dtype=int)
    still = np.ones((calls + 1, loads, rates))
    for sweep in range(SWEEPS):
        after = np.full((loads, rates), float(miss))
        changed = False
        for k in range(calls - 1, -1, -1):
            w = belief * still[k]
            best = np.argmin((w @ yes) * prices - (w * after) @ yes, axis=1)
            changed |= bool((best != pick[:, k]).any())
            pick[:, k] = best
            q = a * yes[:, best].T
            after = after + q * (prices[best][:, None] - after)
        for k in range(calls):
            still[k + 1] = still[k] * (1 - a * yes[:, pick[:, k]].T)
        if not changed and sweep:
            break
    return Plan(prices[pick], (belief * after).sum(axis=1), 1 - (belief * still[calls]).sum(axis=1))
