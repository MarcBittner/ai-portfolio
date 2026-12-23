"""Five days of invented creator-commerce traffic, the same on every run."""

import random
from datetime import datetime, timedelta

START = datetime(2026, 3, 2)
DAYS = 5
WINDOW_DAYS = 7
CREATORS = ["ava.styles", "homewithjun", "fit.marisol", "the.thrift.theo", "nadia.beauty", "outdoors.kai"]
BRANDS = {"Juniper & Oak": (0.12, 85), "Harbor Athletics": (0.10, 60), "Lumen Skin": (0.18, 40), "Fieldstone Home": (0.08, 130)}
CENTS_BRAND = "Harbor Athletics"
CENTS_DAY = 3
LATE_FROM, LATE_TO = 2, 4


def day_of(n: int) -> str:
    return (START + timedelta(days=n - 1)).strftime("%Y-%m-%d")


def generate():
    """Returns (clicks, orders, returns, brand_report). Every row carries the batch (day) that delivered it."""
    rng = random.Random(20260302)
    clicks, orders, returns = [], [], []
    for day in range(1, DAYS + 1):
        base = START + timedelta(days=day - 1)
        for i in range(160):
            shopper = f"s{day}-{i:03d}"
            brand = rng.choice(list(BRANDS))
            at = base + timedelta(seconds=rng.randrange(8 * 3600, 20 * 3600))
            clicks.append([day, f"c{day}-{i:03d}", rng.choice(CREATORS), shopper, brand, at])
            if rng.random() < 0.15:
                clicks.append([day, f"c{day}-{i:03d}b", rng.choice(CREATORS), shopper, brand, at + timedelta(minutes=20)])
            if rng.random() < 0.55:
                price = round(BRANDS[brand][1] * rng.uniform(0.5, 1.8), 2)
                # a tenth of orders come from shoppers who never clicked a creator link
                buyer = shopper if rng.random() > 0.1 else f"direct-{day}-{i}"
                ordered = at + timedelta(minutes=rng.randrange(30, 180))
                late = day == LATE_FROM and rng.random() < 0.25
                orders.append([LATE_TO if late else day, f"o{day}-{i:03d}", buyer, brand, price, ordered])
    report = {}
    for _, _, _, brand, price, ordered in orders:
        key = (ordered.strftime("%Y-%m-%d"), brand)
        count, total = report.get(key, (0, 0.0))
        report[key] = (count + 1, round(total + price, 2))
    for row in orders:
        if row[5].date() < day_of_date(4) and row[0] < 4 and rng.random() < 0.06:
            returns.append([5, row[1]])
    return clicks, orders, returns, [[d, b, c, t] for (d, b), (c, t) in sorted(report.items())]


def day_of_date(n: int):
    return (START + timedelta(days=n - 1)).date()


def batch(day: int, corrected: bool):
    """The files that arrive on one day, including what the senders got wrong."""
    clicks, orders, returns, _ = generate()
    new_orders = [list(r) for r in orders if r[0] == day]
    if day == 2:
        # the network redelivers the end of yesterday's order file
        new_orders += [[2, *r[1:]] for r in [o for o in orders if o[0] == 1][-30:]]
    if day == CENTS_DAY:
        for r in new_orders:
            if r[3] == CENTS_BRAND:
                r[4] = round(r[4] * 100, 2)
    if corrected and day == CENTS_DAY:
        new_orders += [[day, *r[1:]] for r in orders if r[0] == day and r[3] == CENTS_BRAND]
    return [c for c in clicks if c[0] == day], new_orders, [r for r in returns if r[0] == day]
