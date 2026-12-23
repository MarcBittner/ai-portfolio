"""Sample traces and the numeric work on them. Traces are generated on request and stand in for a cycler data store."""
from functools import lru_cache

import numpy as np

SAMPLE_HZ = 10
CV_LIMIT = 4.2
DIP_SPAN = 10


def ocv(soc, age):
    """Open-circuit voltage. Three tanh steps give dQ/dV its peaks; `age` shrinks and shifts them."""
    v = 3.45 + 0.30 * soc + 0.2 * np.tanh((soc - 0.04) * 18)
    v += (0.08 - 0.35 * age) * np.tanh((soc - 0.35) * 14)
    v += 0.09 * np.tanh((soc - 0.72) * 11) + 0.03 * soc**6
    return v


def _discharge(capacity_ah, resistance_mohm, age, samples):
    soc = np.linspace(1.0, 0.0, samples)
    current = capacity_ah * 3600 / (samples / SAMPLE_HZ)
    volts = ocv(soc, age) - current * resistance_mohm / 1000 - 0.25 * np.exp(-soc * 30)
    return volts, current


@lru_cache(maxsize=6)
def cycle_trace(seed, number, capacity_ah, resistance_mohm, rated_ah, charge_c_rate, dropout):
    """One full cycle: constant-current charge, constant-voltage taper, rest, 1C discharge, rest."""
    rng = np.random.default_rng((seed, number))
    age = max(0.0, 1 - capacity_ah / rated_ah)
    r = resistance_mohm / 1000
    cc_n = int(0.8 * 3600 / charge_c_rate * SAMPLE_HZ)
    cv_n, rest_n, dis_n = 12_000, 6_000, int(3600 * SAMPLE_HZ * capacity_ah / rated_ah)

    cc_current = rated_ah * charge_c_rate
    cc_v = np.minimum(ocv(np.linspace(0, 0.82, cc_n), age) + cc_current * r, CV_LIMIT)
    taper = np.exp(-np.linspace(0, 3.0, cv_n))
    rest_hi = CV_LIMIT - 0.06 * (1 - np.exp(-np.linspace(0, 6, rest_n)))
    dis_v, dis_current = _discharge(capacity_ah, resistance_mohm, age, dis_n)
    rest_lo = dis_v[-1] + 0.3 * (1 - np.exp(-np.linspace(0, 6, rest_n)))

    volts = np.concatenate([cc_v, np.full(cv_n, CV_LIMIT), rest_hi, dis_v, rest_lo])
    amps = np.concatenate([np.full(cc_n, cc_current), cc_current * taper, np.zeros(rest_n),
                           np.full(dis_n, -dis_current), np.zeros(rest_n)])
    volts = volts + rng.normal(0, 0.0015, volts.size)
    if dropout:
        # 3 samples (0.3 s): short enough that taking every Nth sample usually steps over it.
        at = cc_n + cv_n + rest_n + int(dis_n * 0.43) + 7
        volts[at:at + 3] -= np.array([0.22, 0.41, 0.19])
    seconds = np.arange(volts.size) / SAMPLE_HZ
    for a in (seconds, volts, amps):
        a.setflags(write=False)
    return seconds, volts, amps


def sharpest_dip(volts):
    """Index and depth of the deepest sample below both of its neighbours DIP_SPAN away: a spike, not a slope."""
    if volts.size <= 2 * DIP_SPAN:
        return 0, 0.0
    depth = np.minimum(volts[: -2 * DIP_SPAN], volts[2 * DIP_SPAN :]) - volts[DIP_SPAN:-DIP_SPAN]
    at = int(depth.argmax())
    return at + DIP_SPAN, max(0.0, float(depth[at]))


def dip_on_chart(volts, keep, at):
    """How much of the dip at `at` survives when only the `keep` samples are drawn."""
    lo, hi = at - DIP_SPAN, at + DIP_SPAN
    near = keep[(keep >= lo) & (keep <= hi)]
    if not near.size:
        return 0.0
    return max(0.0, float(min(volts[lo], volts[hi]) - volts[near].min()))


def every_nth(values, points):
    return np.arange(0, values.size, max(1, -(-values.size // points)))


def min_max(values, points):
    """Indices of the lowest and highest sample in each bucket, so no extreme is lost."""
    if values.size <= points:
        return np.arange(values.size)
    buckets = max(1, (points - 2) // 2)
    edges = np.linspace(0, values.size, buckets + 1).astype(int)
    keep = [0, values.size - 1]
    for lo, hi in zip(edges[:-1], edges[1:], strict=False):
        part = values[lo:hi]
        keep += [lo + int(part.argmin()), lo + int(part.argmax())]
    return np.unique(keep)


def dq_dv(seed, number, capacity_ah, resistance_mohm, rated_ah, step=0.01):
    """Incremental capacity on discharge, IR-corrected so cycles compare at the same voltage."""
    age = max(0.0, 1 - capacity_ah / rated_ah)
    rng = np.random.default_rng((seed, number, 1))
    volts, current = _discharge(capacity_ah, resistance_mohm, age, 6000)
    volts = volts + current * resistance_mohm / 1000 + rng.normal(0, 0.0004, volts.size)
    charge = np.linspace(0, capacity_ah, volts.size)
    grid = np.arange(3.0, 4.1 + step / 2, step)
    q = np.interp(grid, np.maximum.accumulate(volts[::-1]), charge[::-1])
    return (grid[:-1] + step / 2), np.abs(np.diff(q)) / step


def knee(numbers, capacity):
    """Two straight lines fitted to the fade curve. The breakpoint is a knee only if the second is much steeper."""
    x, y = np.asarray(numbers, float), np.asarray(capacity, float)
    best = None
    for k in range(30, x.size - 30, 5):
        fits = [np.polyfit(x[s], y[s], 1, full=True) for s in (slice(0, k), slice(k, None))]
        error = sum(float(f[1][0]) if f[1].size else 0.0 for f in fits)
        if best is None or error < best[0]:
            best = (error, int(x[k]), fits[0][0][0], fits[1][0][0])
    if best is None:
        return None
    _, at, before, after = best
    return at if after < 0 and after < 2.5 * min(before, -1e-9) else None
