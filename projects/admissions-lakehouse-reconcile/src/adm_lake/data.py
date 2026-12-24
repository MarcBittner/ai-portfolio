"""Invented ticketing and point-of-sale rows for four sites. Same rows on every reset."""

import datetime as dt
import random

SITES = ["Boulevard", "Harbour", "Pier", "Summit"]
CATEGORIES = {"food": (6, 19), "retail": (12, 45), "photo": (15, 25)}
FIRST_DAY = dt.date(2026, 10, 1)
HISTORY_DAYS = 61
PRICE = 24.75


def day_rows(day, version):
    """Rows the two source systems hold for one day, numbered from `version`."""
    rng = random.Random(day.toordinal())
    tickets, sales = [], []
    for s, site in enumerate(SITES):
        for n in range(rng.randint(14, 20)):
            guests = rng.randint(1, 6)
            version += 1
            key = day.toordinal() * 1000 + s * 100 + n
            tickets.append((key, site, day, guests, round(guests * PRICE, 2), version))
        for n in range(rng.randint(16, 24)):
            category = rng.choice(list(CATEGORIES))
            low, high = CATEGORIES[category]
            version += 1
            key = day.toordinal() * 1000 + s * 100 + n
            sales.append((key, site, day, category, rng.randint(low * 4, high * 4) / 4, version))
    return tickets, sales, version
