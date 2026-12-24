"""What a model change is worth, measured on orders whose outcome is known."""

import numpy as np

LOADED_ENOUGH = 0.95


def approve(score, share):
    """Approve this share of orders, lowest score first. Ties go to the earlier order."""
    yes = np.zeros(len(score), bool)
    yes[np.argsort(score, kind="stable")[:int(round(share * len(score)))]] = True
    return yes


def weights(live, holdout_rate):
    """A declined order has no outcome. The few let through at random stand in for the rest."""
    return np.select([live == "approved", live == "holdout"], [1.0, 1 / holdout_rate], 0.0)


def loss_rows(approved, amount, fraud, weight):
    return approved * amount * fraud * weight


def interval(saved, cluster, draws=2000, seed=1):
    """95% range of the total by bootstrap. A whole delivery address is drawn or left out, never one order."""
    _, group = np.unique(cluster, return_inverse=True)
    per_group = np.bincount(group, weights=saved)
    per_group = per_group[per_group != 0]
    if not len(per_group):
        return 0.0, 0.0
    times = np.random.default_rng(seed).poisson(1, (draws, len(per_group)))
    lo, hi = np.percentile(times @ per_group, [2.5, 97.5])
    return float(lo), float(hi)


def loaded_share(known_lags, ages):
    """Share of the chargebacks still to be expected that has already loaded, given how old the orders are."""
    lags = np.sort(known_lags)
    return float(np.mean(np.searchsorted(lags, ages, side="right") / len(lags)))


def verdict(changed, loaded, low, high):
    """The order matters: a feature that changes under replay makes every later number doubtful."""
    if changed:
        return "fix" if low > 0 else "block"
    if loaded < LOADED_ENOUGH:
        return "wait"
    if low > 0:
        return "ready"
    return "worse" if high < 0 else "unproven"
