"""Market simulation fed by the interviews: resample the panel with post-stratification weights."""

import random
import statistics

from .data import SEGMENTS

PRICES = [6, 8, 10, 12, 14, 16, 18, 20, 22, 24]
AWARE = 0.6
HAIRCUT = 0.5
JITTER = 0.12


def _adopts(rng: random.Random, stated_max: float, price: float) -> bool:
    return rng.random() < AWARE and price <= stated_max * rng.lognormvariate(0, JITTER) \
        and rng.random() < HAIRCUT


def simulate(rows: list[dict], seed: int = 3, reps: int = 30, agents: int = 400) -> dict:
    """rows: [{segment, stated_max}]. Returns adoption share and revenue index per price with 90% bands."""
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["segment"]] = counts.get(r["segment"], 0) + 1
    weights = [SEGMENTS[r["segment"]] / counts[r["segment"]] for r in rows]
    rng = random.Random(seed)
    curve = []
    for price in PRICES:
        shares = []
        for _ in range(reps):
            sample = rng.choices(rows, weights=weights, k=agents)
            shares.append(sum(_adopts(rng, s["stated_max"], price) for s in sample) / agents)
        shares.sort()
        lo, hi = shares[int(0.05 * reps)], shares[int(0.95 * reps) - 1]
        mean = statistics.fmean(shares)
        curve.append({"price": price, "adoption": round(mean, 4), "lo": round(lo, 4),
                      "hi": round(hi, 4), "adoption_pct": round(100 * mean, 1),
                      "lo_pct": round(100 * lo, 1), "hi_pct": round(100 * hi, 1), "revenue_index": round(mean * price * 100, 2)})
    best = max(curve, key=lambda c: c["revenue_index"])
    return {"curve": curve, "best_price": best["price"], "agents_per_rep": agents, "reps": reps}
