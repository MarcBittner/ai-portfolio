"""The bill that is not here: how long bills take, the chance one is still coming, and the range."""

import numpy as np

MAX_AGE = 400
DRAWS = 2000


def still_to_come(lags: np.ndarray, seen_for: np.ndarray) -> np.ndarray:
    """Share of bills that take longer than a days, for a = 0..MAX_AGE.

    A bill is only here if its delay fitted into the time since the infusion, so slow bills of recent
    infusions are missing from the data. This is the product-limit curve read backwards in time
    (the same arithmetic as development factors): at each delay s, compare the bills that took exactly s
    with all bills that took at most s among infusions old enough to have shown a delay of s.
    """
    lags = np.clip(lags, 0, MAX_AGE)
    seen_for = np.clip(seen_for, 0, MAX_AGE)
    exact = np.bincount(lags, minlength=MAX_AGE + 1).astype(float)
    opened = np.bincount(lags, minlength=MAX_AGE + 2).astype(float)
    closed = np.bincount(seen_for + 1, minlength=MAX_AGE + 2).astype(float)
    at_risk = np.cumsum(opened - closed)[: MAX_AGE + 1]
    step = 1 - np.divide(exact, at_risk, out=np.zeros_like(exact), where=at_risk > 0)
    arrived_by = np.ones(MAX_AGE + 1)
    arrived_by[:-1] = np.cumprod(step[::-1])[::-1][1:]
    return 1 - arrived_by


def chance_open(h: float, c: float, m: float, s_h: float, s_c: float) -> tuple[float, float]:
    """For an infusion with no bill yet: chance a hospital bill, or a center or home bill, is still coming.

    h, c, m: shares of finished infusions billed by a hospital, billed by center or home, never billed.
    s_h, s_c: share of those bills that take longer than this infusion's age.
    """
    total = h * s_h + c * s_c + m
    return (h * s_h / total, c * s_c / total) if total else (0.0, 0.0)


def member_range(saved: np.ndarray, extra: np.ndarray, seed: int) -> tuple[float, float]:
    """5th and 95th percentile of the total when whole members are drawn again.

    saved[m] is what member m has in the figure, extra[m, draw] what bills not yet here would change.
    """
    members, draws = extra.shape
    rng = np.random.default_rng(seed)
    counts = rng.multinomial(members, np.full(members, 1 / members), size=draws)
    totals = (counts * (saved[None, :] + extra.T)).sum(axis=1)
    low, high = np.percentile(totals, [5, 95])
    return float(low), float(high)
