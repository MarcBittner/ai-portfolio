"""Made-up sales of a made-up shop chain: two clean months and one month with three silent errors."""

import random
import sqlite3
from datetime import date, timedelta

STORES = {
    "Austin": "United States",
    "Denver": "United States",
    "Portland": "United States",
    "Bristol": "United Kingdom",
    "Leeds": "United Kingdom",
    "Puebla": "Mexico",
    "Toluca": "Mexico",
}
PRODUCTS = {
    "Kettle": 3400, "Toaster": 2900, "Desk lamp": 2200, "Bath towel": 1400,
    "Mug set": 1800, "Frying pan": 2700, "Doormat": 1600, "Storage box": 900,
}
PRICE_LEVEL = {"United States": 1.0, "United Kingdom": 1.1, "Mexico": 0.9}

SALE_DAYS = {date(2026, 9, d) for d in (5, 6, 7)} | {date(2026, 11, d) for d in (27, 28, 29)}
CLOSED_SUNDAYS = "Bristol"

DOUBLE_LOADED_DAY = date(2026, 11, 10)
SILENT_STORE, LAST_FEED_DAY = "Leeds", date(2026, 11, 19)
PESO_COUNTRY, PESOS_FROM, PESOS_PER_DOLLAR = "Mexico", date(2026, 11, 30), 18

COLUMNS = "receipt, line, sold_on, store, country, product, qty, unit_cents, amount_cents"
MONTHS = {9: "sales_september", 10: "sales_october", 11: "sales_november"}


def _days():
    d = date(2026, 9, 1)
    while d <= date(2026, 11, 30):
        yield d
        d += timedelta(days=1)


def _sales():
    """What the tills really sold, all amounts in US cents."""
    rng = random.Random(11)
    receipt = 10_000
    for day in _days():
        for store, country in STORES.items():
            if store == CLOSED_SUNDAYS and day.weekday() == 6:
                continue
            lines = rng.randint(9, 11)
            if day.weekday() >= 5:
                lines = round(lines * 1.4)
            if day in SALE_DAYS:
                lines *= 2
            while lines:
                receipt += 1
                in_receipt = min(lines, rng.randint(1, 3))
                lines -= in_receipt
                for line in range(1, in_receipt + 1):
                    product = rng.choice(list(PRODUCTS))
                    unit = PRODUCTS[product] * PRICE_LEVEL[country] * rng.uniform(0.97, 1.03)
                    if day in SALE_DAYS:
                        unit *= 0.7
                    unit = round(unit)
                    qty = rng.choice((1, 1, 1, 2, 2, 3))
                    yield (f"R-{receipt}", line, day.isoformat(), store, country, product, qty, unit, unit * qty)


def build(conn: sqlite3.Connection) -> None:
    """Three monthly tables as they arrived, plus the file the silent store sends again when asked."""
    for table in (*MONTHS.values(), "resent"):
        conn.execute(
            f"CREATE TABLE {table} (receipt TEXT, line INT, sold_on TEXT, store TEXT, country TEXT,"
            " product TEXT, qty INT, unit_cents INT, amount_cents INT)"
        )
    marks = ",".join("?" * 9)
    for row in _sales():
        day = date.fromisoformat(row[2])
        table = MONTHS[day.month]
        if day.month == 11:
            if row[3] == SILENT_STORE and day > LAST_FEED_DAY:
                conn.execute(f"INSERT INTO resent VALUES ({marks})", row)
                continue
            if row[4] == PESO_COUNTRY and day >= PESOS_FROM:
                row = (*row[:7], row[7] * PESOS_PER_DOLLAR, row[8] * PESOS_PER_DOLLAR)
        copies = 2 if day == DOUBLE_LOADED_DAY else 1
        conn.executemany(f"INSERT INTO {table} VALUES ({marks})", [row] * copies)
