"""When will a measure reach its limit? Growth per unit of traffic, fitted per customer.

Next week is not a straight line: traffic follows the hour and the weekday. So each customer's own
past days of the same weekday are drawn again and again, and the answer is a span, never one minute.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .model import HOURS_PER_DAY, KEYS, Observed

DRAWS = 400
AHEAD_DAYS = 14
SPAN = (2.5, 97.5)
NOISE_SPREAD = 3.0  # set on practice weeks until the span held about 9 failures in 10


@dataclass
class Forecast:
    customer: str
    earliest: float | None  # hours since the start of the measurements
    middle: float | None
    latest: float | None
    low: np.ndarray  # band for the drawing, one value per hour ahead
    high: np.ndarray


def forecast(obs: Observed, customer: str, measure: str, change_hour: int, limit: float = 100.0) -> Forecast:
    rng = np.random.default_rng([obs.customers.index(customer), change_hour])
    y = obs.series(customer, measure)
    r = obs.series(customer, "new_connections")
    hours = y.size
    since = np.where(np.arange(hours) >= change_hour, r * 3600.0, 0.0)
    carried = np.cumsum(since)
    scale = max(float(carried[-1]), 1.0)
    x = np.stack([np.ones(hours), r / 1000.0, carried / scale], axis=1)

    days = hours // HOURS_PER_DAY
    xd = x.reshape(days, HOURS_PER_DAY, 3)
    yd = y.reshape(days, HOURS_PER_DAY)
    picks = rng.integers(0, days, (DRAWS, days))
    weights = np.stack([np.bincount(p, minlength=days) for p in picks]).astype(float)
    gram = np.einsum("bd,dhi,dhj->bij", weights, xd, xd) + np.eye(3) * 1e-9
    moment = np.einsum("bd,dhi,dh->bi", weights, xd, yd)
    coef = np.linalg.solve(gram, moment[..., None])[..., 0]
    # each draw starts from where the line stands today
    residual = y - coef @ x.T
    coef[:, 0] += residual[:, -2 * HOURS_PER_DAY :].mean(axis=1)

    daily_r = r.reshape(days, HOURS_PER_DAY)
    totals = daily_r.sum(axis=1)[-5 * 7 :].reshape(5, 7).sum(axis=1)
    growth = float(np.clip(np.polyfit(np.arange(5), np.log(totals), 1)[0], -0.02, 0.03))

    # history day d and future day days+j share a weekday when d % 7 == (days + j) % 7
    future = np.empty((DRAWS, AHEAD_DAYS, HOURS_PER_DAY))
    for j in range(AHEAD_DAYS):
        same = np.array([d for d in range(days - 28, days) if d % 7 == (days + j) % 7])
        chosen = rng.choice(same, DRAWS)
        age = (days + j - chosen) / 7.0
        future[:, j] = daily_r[chosen] * ((1 + growth) ** age)[:, None]
    future = future.reshape(DRAWS, -1)
    ahead = carried[-1] + np.cumsum(future * 3600.0, axis=1) * (1.0 if change_hour < hours else 0.0)
    noise = residual[np.arange(DRAWS), rng.integers(hours - 7 * HOURS_PER_DAY, hours, DRAWS)] * NOISE_SPREAD
    path = coef[:, :1] + coef[:, 1:2] * future / 1000.0 + coef[:, 2:3] * ahead / scale + noise[:, None]

    over = path >= limit
    first = np.where(over.any(axis=1), over.argmax(axis=1), np.inf) + hours
    ordered = np.sort(first)

    def pick(q: float) -> float | None:
        value = ordered[min(DRAWS - 1, int(q / 100 * DRAWS))]
        return None if np.isinf(value) else float(value)

    low, high = np.percentile(path, SPAN, axis=0)
    return Forecast(customer, pick(SPAN[0]), pick(50), pick(SPAN[1]), low, high)


def climbs(obs: Observed, customer: str, measure: str, change_hour: int) -> bool:
    """True if the measure fills up with traffic since the change, False if it stepped up once and stayed."""
    y = obs.series(customer, measure)
    r = obs.series(customer, "new_connections")
    on = np.arange(y.size) >= change_hour
    errors = []
    for extra in (np.cumsum(np.where(on, r, 0.0)), on.astype(float)):
        x = np.stack([np.ones(y.size), r, extra / max(float(extra[-1]), 1.0)], axis=1)
        coef = np.linalg.lstsq(x, y, rcond=None)[0]
        errors.append(float(((x @ coef - y) ** 2).sum()))
    return errors[0] < errors[1]


def measure_index(measure: str) -> int:
    return KEYS.index(measure)
