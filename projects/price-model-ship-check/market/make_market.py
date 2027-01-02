"""The made-up market. No real car, seller or price. Training code never reads this file; it sees sales only."""

import datetime as dt
import sqlite3

import numpy as np

KINDS = ["small car", "family car", "small SUV", "large SUV", "pickup", "diesel pickup", "van", "electric car"]
SHARES = [0.13, 0.16, 0.17, 0.12, 0.13, 0.09, 0.09, 0.11]
BASE = [11000, 15000, 19000, 30000, 29000, 39000, 18000, 24000]
CODES = ["SC", "FC", "SS", "LS", "PU", "DP", "VN", "EC"]
DRIVES = ["two-wheel", "four-wheel"]
REGIONS = ["north", "south", "east", "west"]
SELLER_TYPES = ["franchise dealer", "independent dealer", "fleet"]
NOTES = {
    "body": ["dent on left door", "scratches on rear bumper", "dent in tailgate"],
    "mechanical": ["engine noise at idle", "oil leak under engine", "transmission slips"],
    "structure": ["rust on frame", "frame repair seen"],
}

CUT = dt.date(2026, 11, 30)  # both versions are trained before this day
TEST_DAYS = 28
FIRST_MONTH = (2024, 12)
MONTHS = 24  # December 2024 to November 2026; the test weeks are month 24

# Electric cars: flat for a long time, then up, then flat again.
ELECTRIC = KINDS.index("electric car")
RISE_FROM, RISE_TO, RISE_PER_MONTH = 16, 22, 0.022


def true_levels(rng, moved=None):
    """Log price level of each kind (rows) in each month (columns 0..24). The last column is the test weeks."""
    month = np.arange(MONTHS + 1)
    levels = np.outer(rng.uniform(-0.0006, 0.0006, len(KINDS)), month)
    if moved is None:
        moved = (ELECTRIC, RISE_FROM, RISE_TO, RISE_PER_MONTH)
    if moved:
        kind, start, end, step = moved
        levels[kind] += step * np.clip(month - start, 0, end - start)
    return levels


def month_of(day):
    return (day.year - FIRST_MONTH[0]) * 12 + day.month - FIRST_MONTH[1]


class Market:
    def __init__(self, seed, moved=None, sellers=300, trim_effect=0.0):
        rng = np.random.default_rng(seed)
        self.levels = true_levels(rng, moved)
        self.line_effect = rng.normal(0, 0.14, (len(KINDS), 6))
        self.line_share = rng.dirichlet(np.full(6, 1.5), len(KINDS))
        size = rng.lognormal(0, 0.8, sellers)
        self.seller_share = size / size.sum()
        # Dealers specialize, so the cars of one seller are alike.
        self.seller_mix = rng.dirichlet(np.array(SHARES) * 12, sellers)
        self.seller_effect = rng.normal(0, 0.03, sellers)
        self.seller_type = rng.integers(0, 3, sellers)
        self.seller_region = rng.integers(0, 4, sellers)
        self.trim_effect = trim_effect

    def cars(self, rng, n):
        seller = rng.choice(len(self.seller_share), n, p=self.seller_share)
        u = rng.random(n)
        kind = (u[:, None] > np.cumsum(self.seller_mix[seller], axis=1)).sum(axis=1).clip(0, 7)
        line = (rng.random(n)[:, None] > np.cumsum(self.line_share[kind], axis=1)).sum(axis=1).clip(0, 5)
        age = np.clip(rng.gamma(3.0, 2.0, n), 1, 16).round(1)
        miles = (age * 11500 * rng.lognormal(0, 0.35, n)).round(-2).astype(int)
        grade = np.clip(rng.normal(3.6 - 0.07 * age, 0.6, n), 0, 5).round(1)
        awd = (rng.random(n) < np.array([0.05, 0.2, 0.6, 0.7, 0.7, 0.8, 0.2, 0.45])[kind]).astype(int)
        warn = (rng.random(n) < 0.05 + 0.012 * age).astype(int)
        damage = rng.random((n, 3)) < np.array([0.25, 0.08, 0.05])
        trim = rng.integers(0, 3, n)
        return {"seller": seller, "kind": kind, "line": line, "age": age, "miles": miles, "grade": grade,
                "drive": awd, "warn": warn, "damage": damage, "trim": trim}

    def price(self, rng, c, month):
        kind, n = c["kind"], len(c["kind"])
        awd_worth = np.array([0.03, 0.04, 0.06, 0.07, 0.13, 0.12, 0.03, 0.06])[kind]
        age_rate = np.array([0.085, 0.09, 0.08, 0.085, 0.065, 0.055, 0.09, 0.11])[kind]
        log_price = (
            np.log(np.array(BASE)[kind]) + self.line_effect[kind, c["line"]]
            - age_rate * c["age"] - 0.0022 * (c["miles"] / 1000 - 11.5 * c["age"]) - 0.0007 * c["miles"] / 1000
            + 0.09 * (c["grade"] - 3) + awd_worth * c["drive"] - 0.09 * c["warn"]
            - c["damage"] @ np.array([0.04, 0.12, 0.10])
            + np.array([0.025, 0.0, -0.02])[self.seller_type[c["seller"]]]
            + np.array([-0.02, 0.0, 0.01, 0.025])[self.seller_region[c["seller"]]]
            + self.seller_effect[c["seller"]] + self.trim_effect * (c["trim"] - 1)
            + self.levels[kind, month] + rng.normal(0, 0.065, n)
        )
        return (np.exp(log_price) / 25).round() * 25

    def sales(self, seed, train_n=54000, test_n=6000, twice=0.02):
        """All sales: before the cut over 24 months, then every car sold in the four test weeks."""
        rng = np.random.default_rng(seed)
        first = dt.date(*FIRST_MONTH, 1)
        days = np.concatenate([
            np.sort(rng.integers(0, (CUT - first).days, train_n)),
            np.sort(rng.integers((CUT - first).days, (CUT - first).days + TEST_DAYS, test_n)),
        ])
        dates = [first + dt.timedelta(int(d)) for d in days]
        month = np.array([MONTHS if d >= CUT else month_of(d) for d in dates])
        n = train_n + test_n
        cars = self.cars(rng, n)
        car_key = np.arange(n)
        # Some cars come back: same car, later day, more miles.
        for later in rng.choice(np.arange(n // 2, n), int(n * twice), replace=False):
            earlier = int(rng.integers(0, n // 2))
            for name in ("kind", "line", "drive", "trim", "damage"):
                cars[name][later] = cars[name][earlier]
            cars["age"][later] = round(cars["age"][earlier] + (days[later] - days[earlier]) / 365, 1)
            cars["miles"][later] = cars["miles"][earlier] + int(rng.integers(1, 90)) * 100
            car_key[later] = car_key[earlier]
        price = self.price(rng, cars, month)
        return self._rows(rng, cars, car_key, dates, price)

    def _rows(self, rng, c, car_key, dates, price):
        rows = []
        for i in range(len(price)):
            notes = "; ".join(str(rng.choice(NOTES[k])) for j, k in enumerate(NOTES) if c["damage"][i, j])
            bids = int(rng.poisson(6))
            rows.append((
                i + 1, int(car_key[i]), dates[i].isoformat(), int(c["seller"][i]) + 1, KINDS[c["kind"][i]],
                f"{CODES[c['kind'][i]]}-{c['line'][i] + 1}", float(c["age"][i]), int(c["miles"][i]),
                float(c["grade"][i]), DRIVES[c["drive"][i]], REGIONS[self.seller_region[c["seller"][i]]],
                SELLER_TYPES[self.seller_type[c["seller"][i]]], int(c["warn"][i]), notes, int(c["trim"][i]),
                bids, float(price[i] * (1 - 0.004 * rng.random())), float(price[i]),
            ))
        return rows


SCHEMA = """CREATE TABLE sales (sale_id INTEGER PRIMARY KEY, car_key INTEGER, sold_on TEXT, seller INTEGER,
 kind TEXT, model_line TEXT, age_years REAL, miles INTEGER, grade REAL, drive TEXT, region TEXT, seller_type TEXT,
 warning_lights INTEGER, damage_notes TEXT, trim INTEGER, bids INTEGER, highest_bid REAL, price REAL)"""


def to_db(rows, path=":memory:"):
    con = sqlite3.connect(path)
    con.execute("DROP TABLE IF EXISTS sales")
    con.execute(SCHEMA)
    con.executemany(f"INSERT INTO sales VALUES ({','.join('?' * 18)})", rows)
    con.commit()
    return con
