"""Invented daily order data for six fresh products."""

from __future__ import annotations

from datetime import date, timedelta

import numpy as np

START = date(2024, 1, 1)
HISTORY_DAYS = 730
LIVE_LIMIT = 168
HORIZON = 14
LIVE_BLOCK = 56
# How much harder promotions pull once the market has shifted.
SHIFTED_PROMO_LIFT = 0.5

# name, base units, cost per unit wasted, margin lost per unit short, shift multiplier
PRODUCTS = [
    ("Whole milk 1 L", 420, 0.60, 1.10, 1.00),
    ("Greek yogurt 500 g", 180, 1.20, 2.40, 0.70),
    ("Bagged salad", 150, 1.50, 2.20, 1.45),
    ("Chicken breast 1 kg", 120, 3.00, 5.50, 1.00),
    ("Orange juice 1 L", 200, 0.70, 1.60, 0.80),
    ("Strawberries 400 g", 90, 1.80, 3.20, 1.35),
]


def day_date(day: int) -> date:
    return START + timedelta(days=day)


class World:
    """Demand, promotions and price for every product and day. Live days are revealed by `advance`."""

    def __init__(self, seed: int = 11):
        rng = np.random.default_rng(seed)
        total = HISTORY_DAYS + LIVE_LIMIT + HORIZON
        days = np.arange(total)
        weekday = days % 7
        season = np.sin(2 * np.pi * (days - 100) / 365.25)
        self.promo = np.zeros((len(PRODUCTS), total))
        self.price = np.ones((len(PRODUCTS), total))
        self.expected = np.zeros((len(PRODUCTS), total))
        self.noise = rng.lognormal(0.0, 0.09, (len(PRODUCTS), total))
        for i, (_, base, *_rest) in enumerate(PRODUCTS):
            for start in range(int(rng.integers(5, 25)), total - 5, 35):
                begin = start + int(rng.integers(0, 10))
                self.promo[i, begin : begin + 5] = 1
                self.price[i, begin : begin + 5] = 0.85
            week = np.array([0.90, 0.86, 0.92, 1.00, 1.18, 1.30, 0.84])[weekday]
            yearly = 1 + (0.25 if i in (2, 5) else 0.07) * season
            self.expected[i] = base * week * yearly * (1 + 0.32 * self.promo[i])
        self.units = np.round(self.expected * self.noise)[:, :HISTORY_DAYS]

    @property
    def days(self) -> int:
        return self.units.shape[1]

    def advance(self, count: int, shifted: bool) -> int:
        count = min(count, HISTORY_DAYS + LIVE_LIMIT - self.days)
        if count <= 0:
            return 0
        block = slice(self.days, self.days + count)
        multiplier = np.array([p[4] if shifted else 1.0 for p in PRODUCTS])[:, None]
        lift = 1 + (SHIFTED_PROMO_LIFT if shifted else 0) * self.promo[:, block]
        new = np.round(self.expected[:, block] * self.noise[:, block] * multiplier * lift)
        self.units = np.concatenate([self.units, new], axis=1)
        return count


def export_rows(world: World, feed: str) -> list[tuple[int, int, float | None]]:
    """The (product, day, units) export the pipeline reads. The broken feed damages the last two weeks."""
    rows: list[tuple[int, int, float | None]] = [
        (p, d, float(world.units[p, d])) for p in range(len(PRODUCTS)) for d in range(world.days)
    ]
    if feed != "broken":
        return rows
    last = world.days - 1
    damaged = []
    for p, d, units in rows:
        if d == last - 3:
            continue
        if p == 1 and d > last - 10:
            units = None
        if p == 3 and d == last - 6:
            units = -units
        damaged.append((p, d, units))
        if p == 0 and d == last - 1:
            damaged.append((p, d, units))
    return damaged


def quality_checks(rows: list[tuple[int, int, float | None]], expected_days: int) -> list[dict]:
    keys = [(p, d) for p, d, _ in rows]
    empty = sum(1 for *_, u in rows if u is None)
    negative = sum(1 for *_, u in rows if u is not None and u < 0)
    duplicates = len(keys) - len(set(keys))
    missing = len(PRODUCTS) * expected_days - len(set(keys))
    return [
        {"check": name, "found": found, "passed": found == 0}
        for name, found in (
            ("Empty order quantities", empty),
            ("Negative order quantities", negative),
            ("Duplicated product and day", duplicates),
            ("Missing product and day", missing),
        )
    ]
