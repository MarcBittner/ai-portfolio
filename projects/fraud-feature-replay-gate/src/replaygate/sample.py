"""An invented order log with fraud rings, late chargebacks and a live model that declines some orders."""

from dataclasses import dataclass

import numpy as np

SEED = 12
START = np.datetime64("2025-01-01", "us")
DAY = np.timedelta64(1, "D")
DAYS = 480
PER_DAY = 240
RINGS = 160
HOLDOUT_RATE = 0.10
DECLINE_SHARE = 0.04


@dataclass
class Sample:
    orders: dict
    chargebacks: dict
    live: np.ndarray


def _seconds(x):
    return (np.asarray(x) * 86400).astype("timedelta64[s]").astype("timedelta64[us]")


def generate(seed: int = SEED) -> Sample:
    rng = np.random.default_rng(seed)
    n = DAYS * PER_DAY
    n_ring, n_single = int(n * .014), int(n * .007)
    n_good = n - n_ring - n_single

    # Ring orders: one drop address each, a small pool of devices, a new buyer nearly every time.
    start = rng.uniform(-60, DAYS - 10, RINGS)
    length = np.where(rng.random(RINGS) < .25, rng.uniform(120, 300, RINGS), rng.uniform(15, 80, RINGS))
    lo, hi = np.maximum(start, 0), np.minimum(start + length, DAYS)
    share = np.maximum(hi - lo, 1) * rng.uniform(.5, 1.5, RINGS)
    ring = rng.choice(RINGS, n_ring, p=share / share.sum())
    ring_day = rng.uniform(lo[ring], np.maximum(hi[ring], lo[ring] + 1))

    # Good buyers come back, and one in twenty ships to an address that others use too.
    buyer = rng.integers(0, n_good // 3, n_good)
    home = 10_000 + buyer
    shared = rng.random(n_good) < .05
    home[shared] = rng.integers(5_000, 5_400, shared.sum())
    at_drop = rng.random(n_good) < .0015
    home[at_drop] = rng.integers(0, RINGS, at_drop.sum())

    day = np.concatenate([rng.uniform(0, DAYS, n_good), ring_day, rng.uniform(0, DAYS, n_single)])
    kind = np.repeat([0, 1, 2], [n_good, n_ring, n_single])
    fraud = kind > 0
    buyers = np.concatenate([buyer, 200_000 + np.arange(n_ring), 300_000 + np.arange(n_single)])
    device = np.concatenate([10_000 + buyer, ring * 6 + rng.integers(0, 6, n_ring), 400_000 + np.arange(n_single)])
    address = np.concatenate([home, ring, 500_000 + np.arange(n_single)])

    def by_kind(good, ringed, single):
        return np.choose(kind, [good, ringed, single])

    amount = np.round(np.exp(rng.normal(by_kind(4.35, 5.05, 5.35), .65)), 2)
    age = np.floor(rng.exponential(by_kind(520, 260, 60))) * (rng.random(n) > by_kind(.25, .35, .5))
    km = np.round(np.exp(rng.normal(by_kind(2.6, 3.9, 5.4), 1.4)), 1)
    express = (rng.random(n) < by_kind(.18, .33, .5)).astype(int)
    avs = (rng.random(n) < by_kind(.93, .80, .55)).astype(int)

    order = np.argsort(day, kind="stable")
    day, fraud, buyers, device, address, amount, age, km, express, avs = (
        x[order] for x in (day, fraud, buyers, device, address, amount, age, km, express, avs))
    day = np.minimum(day, DAYS - .001)
    ordered_at = START + _seconds(day)

    risk = (.9 * np.log(amount) - .35 * np.log1p(age) + .5 * np.log1p(km) + .8 * express - 1.6 * avs
            + rng.normal(0, .5, n))
    would_decline = risk > np.quantile(risk, 1 - DECLINE_SHARE)
    let_through = rng.random(n) < HOLDOUT_RATE
    live = np.where(~would_decline, "approved", np.where(let_through, "holdout", "declined"))

    ids = np.arange(100_001, 100_001 + n)
    disputed = day + np.clip(rng.gamma(2.2, 14, n), 2, 118)
    loaded = disputed + rng.uniform(4, 24, n)
    has = fraud & (live != "declined") & (loaded < DAYS)
    return Sample(
        orders=dict(order_id=ids, ordered_at=ordered_at, buyer_id=buyers, device_id=device, ship_address_id=address,
                    amount=amount, account_age_days=age.astype(int), ip_ship_km=km, express=express, avs_match=avs),
        chargebacks=dict(order_id=ids[has], buyer_id=buyers[has], device_id=device[has], ship_address_id=address[has],
                         amount=amount[has], disputed_at=START + _seconds(disputed[has]),
                         loaded_at=START + _seconds(loaded[has])),
        live=live,
    )
