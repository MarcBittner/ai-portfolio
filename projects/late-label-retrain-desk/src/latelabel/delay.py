"""How fast outcomes are filed, learned from rows that are partly too young to show theirs.

Reading time backwards from the end of the window removes the bias: a row takes part on day k only if it is
at least k days old. This is the chain-ladder method of insurance reserving, one day at a time.
"""
import numpy as np


def _backwards(delay, age, window):
    """For each day k: outcomes filed on day k, and outcomes filed by day k, among rows at least k days old."""
    filed = np.zeros(window + 1)
    at_risk = np.zeros(window + 1)
    for k in range(window + 1):
        old_enough = age >= k
        filed[k] = np.count_nonzero(old_enough & (delay == k))
        at_risk[k] = np.count_nonzero(old_enough & (delay <= k))
    return filed, at_risk


def filed_share(delay, age, window):
    """share[d]: part of all outcomes that are filed within d days."""
    filed, at_risk = _backwards(delay, age, window)
    share = np.ones(window + 1)
    for k in range(window, 0, -1):
        share[k - 1] = share[k] * (1 - filed[k] / at_risk[k]) if at_risk[k] else share[k]
    return share


def share_variance(delay, age, window):
    """Variance of log(share[d]), Greenwood's formula read backwards."""
    filed, at_risk = _backwards(delay, age, window)
    var = np.zeros(window + 1)
    for k in range(window, 0, -1):
        n, d = at_risk[k], filed[k]
        var[k - 1] = var[k] + (d / (n * (n - d)) if n > d else 0)
    return var


def speed_test(delay, age, recent, window):
    """Log-rank z in backwards time: positive means recent outcomes are filed later, negative means sooner."""
    observed = expected = variance = 0.0
    filed, at_risk = _backwards(delay, age, window)
    filed1, at_risk1 = _backwards(delay[recent], age[recent], window)
    for k in range(window + 1):
        n, d, n1 = at_risk[k], filed[k], at_risk1[k]
        if n < 2 or not d:
            continue
        observed += filed1[k]
        expected += d * n1 / n
        variance += d * (n1 / n) * (1 - n1 / n) * (n - d) / (n - 1)
    # Backwards, an outcome "happens" early when its delay is long, so the sign already reads as "later".
    return (observed - expected) / variance**0.5 if variance > 0 else 0.0
