"""Makes the invented shop: three brands, four channels, 18 months of orders and the region tests."""

import csv
import json
import random
import sys
import tempfile
from datetime import date, datetime, timedelta
from pathlib import Path

import duckdb

from . import schema, stats, weeks

LAST_MONTH = date(2026, 12, 1)
RELEASE_DAY = 10
BRANDS = ["A", "B", "C"]
CHANNELS = ["paid_social", "paid_search", "video", "marketplace_ads"]

# spend in the last month; planted cost of one added customer on average and for the next dollar
# (None: no test was run); new customers a month; margin in month 1 and in each later month.
ROWS = {
    ("A", "paid_social"): (70000, 130, 185, 790, 42, 11),
    ("A", "paid_search"): (45000, 100, 170, 770, 48, 8),
    ("A", "video"): (96000, 110, 145, 1000, 24, 18),
    ("B", "paid_social"): (90000, 170, 250, 800, 55, 9),
    ("B", "paid_search"): (35000, 10**9, 10**9, 420, 50, 8),
    ("B", "video"): (30000, None, None, 180, 30, 14),
    ("C", "paid_social"): (55000, 125, 190, 660, 40, 10),
    ("C", "paid_search"): (30000, None, None, 240, 46, 8),
    ("C", "video"): (25000, None, None, 150, 28, 13),
}
MARKET = {"A": (40000, 610), "B": (28000, 380), "C": (22000, 300)}
TEST_WEEKS = {"off": (date(2026, 8, 31), date(2026, 9, 27)), "more": (date(2026, 10, 5), date(2026, 11, 1))}


def months_back(n):
    y, m = divmod(LAST_MONTH.year * 12 + LAST_MONTH.month - 1 - n, 12)
    return date(y, m + 1, 1)


class Shop:
    def __init__(self, folder):
        self.rng = random.Random(18)
        self.number = 0
        self.customers = 0
        self.files = {t: (folder / f"{t}.csv").open("w", newline="")
                      for t in ("orders", "events", "refunds")}
        self.out = {t: csv.writer(f) for t, f in self.files.items()}

    def order(self, when, customer, brand, channel, margin, renewal=False, market=False,
              cancelled=False, test=False):
        self.number += 1
        name = f"#{100000 + self.number}"
        price = round((margin + 8) / 0.67 * self.rng.uniform(0.9, 1.1), 2)
        refunded = 0.0
        if self.rng.random() < 0.03:
            refunded = round(price * 0.4, 2)
            self.out["refunds"].writerow([name, when + timedelta(days=self.rng.randrange(3, 35)), refunded])
        self.out["orders"].writerow([
            name, when, when if cancelled else None, test, customer, brand, channel,
            "marketplace" if market else "shop", price, refunded, round(price * 0.30, 2), 8.0,
            round(price * 0.03, 2), renewal])
        return name

    def moment(self, month):
        return datetime(month.year, month.month, 1) + timedelta(
            days=self.rng.randrange(28 if month != LAST_MONTH else 31), seconds=self.rng.randrange(86400))

    def report(self, name, when, brand, channel, new):
        """What the ad platform receives for one purchase."""
        copy = [brand, channel, "server", "Purchase", name, name, when, new]
        self.out["events"].writerow(copy)
        if channel == "paid_social" and self.rng.random() < 0.72:
            released = brand == "B" and when >= datetime(2026, 12, RELEASE_DAY)
            self.out["events"].writerow([brand, channel, "browser", "Purchase", None if released else name,
                                         name, when + timedelta(seconds=3), new])

    def cohorts(self):
        rng = self.rng
        for (brand, channel), (_, _, _, per_month, first, later) in ROWS.items():
            for age in range(17, -1, -1):
                month = months_back(age)
                size = per_month if age == 0 else int(per_month * rng.uniform(0.9, 1.1))
                for _ in range(size):
                    self.customers += 1
                    who = f"c{self.customers}"
                    when = self.moment(month)
                    name = self.order(when, who, brand, channel, first)
                    if age == 0:
                        self.report(name, when, brand, channel, True)
                    for after in range(1, min(age, 11) + 1):
                        if rng.random() >= 0.25:
                            continue
                        other = rng.choice(BRANDS) if rng.random() < 0.04 else brand
                        again = self.moment(months_back(age - after))
                        self.order(again, who, other, channel, later / 0.25, renewal=other == brand)
            for _ in range(per_month // 5):
                month = months_back(rng.randrange(18))
                self.order(self.moment(month), f"x{self.number}", brand, channel, first,
                           cancelled=rng.random() < 0.8, test=rng.random() < 0.2)
        for brand, (_, claimed) in MARKET.items():
            for _ in range(claimed * 2):
                self.order(self.moment(LAST_MONTH), None, brand, "marketplace_ads", 35, market=True)


def region_tests(rng):
    rows = []
    for (brand, channel), (_, average, following, *_) in ROWS.items():
        if average is None:
            continue
        for kind, (starts, ends) in TEST_WEEKS.items():
            for pair in range(1, 11):
                usual = rng.uniform(5000, 16000)
                base = usual * rng.uniform(0.018, 0.022)
                added = usual / average
                if kind == "off":
                    spend, effect, extra_effect = 0.0, -added, added
                else:
                    extra_effect = 0.5 * usual / following
                    spend, effect = usual * 1.5, extra_effect
                noise = max(extra_effect, 60) * 0.1
                for arm, cost, count in (("changed", spend, base + added + effect),
                                         ("unchanged", usual, base + added)):
                    rows.append((brand, channel, kind, pair, arm, f"Region {pair:02d}{arm[0].upper()}",
                                 round(cost, 2), max(0, round(count + rng.gauss(0, noise))), starts, ends))
    return rows


def build(path):
    path = Path(path)
    path.unlink(missing_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        shop = Shop(folder)
        shop.cohorts()
        for f in shop.files.values():
            f.close()
        con = duckdb.connect(str(path), config={"threads": 1, "memory_limit": "200MB"})
        schema.create(con)
        for table in shop.files:
            con.execute(f"COPY {table} FROM '{folder / f'{table}.csv'}' (HEADER false)")
    for (brand, channel), (spend, *_) in ROWS.items():
        con.execute("INSERT INTO ad_spend VALUES (?,?,?,?)", [LAST_MONTH, brand, channel, spend])
    for brand, (spend, claimed) in MARKET.items():
        con.execute("INSERT INTO ad_spend VALUES (?,?,?,?)", [LAST_MONTH, brand, "marketplace_ads", spend])
        con.execute("INSERT INTO market_claims VALUES (?,?,?)", [LAST_MONTH, brand, claimed])
    con.executemany("INSERT INTO region_tests VALUES (?,?,?,?,?,?,?,?,?,?)", region_tests(random.Random(95)))
    held, tried = stats.coverage()
    con.execute("CREATE TABLE counted (result VARCHAR)")
    con.execute("INSERT INTO counted VALUES (?)",
                [json.dumps({"weeks": weeks.run(), "coverage": {"held": held, "tried": tried}})])
    con.close()


if __name__ == "__main__":
    build(sys.argv[1])
