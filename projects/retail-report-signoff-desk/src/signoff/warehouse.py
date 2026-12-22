"""Invented retail data in DuckDB: raw feed loads, the retailer control totals and the certified views."""

from __future__ import annotations

from datetime import date, timedelta

import duckdb

WEEK = [date(2026, 3, 2) + timedelta(days=i) for i in range(7)]
RETAILERS = ("Amazon", "Target", "Walmart")
# brand -> weekly (shipped sales, ad spend) scale per retailer
BRANDS = {
    "Northfield Snacks": (1.30, 1.10, 0.95),
    "Harbor Pet Co": (0.90, 0.70, 1.20),
    "Brightleaf Home": (0.60, 1.00, 0.85),
    "Cedar Peak Drinks": (1.05, 0.80, 1.10),
}
LATE_FEED = ("Brightleaf Home", "Walmart", WEEK[5:])
RESENT_MEDIA = ("Harbor Pet Co", "Amazon", WEEK[2:5])

VIEWS = """
CREATE VIEW certified_sales AS
  SELECT brand, retailer, day, units, shipped_sales FROM raw_sales
  QUALIFY row_number() OVER (PARTITION BY brand, retailer, day ORDER BY load_id DESC) = 1;
CREATE VIEW certified_media AS
  SELECT brand, retailer, day, campaign, spend, attributed_sales FROM raw_media
  QUALIFY row_number() OVER (PARTITION BY brand, retailer, day, campaign ORDER BY load_id DESC) = 1;
"""


def _sales_row(scale: float, b: int, r: int, d: int) -> tuple[int, float, float]:
    units = int(scale * (410 + 37 * ((b + 2 * r + d) % 5) + 11 * d))
    shipped = round(units * (8.4 + 0.7 * b + 0.3 * r), 2)
    ordered = round(shipped * (1.062 + 0.004 * (d % 3)), 2)
    return units, shipped, ordered


def build() -> duckdb.DuckDBPyConnection:
    db = duckdb.connect(":memory:", config={"threads": 1, "memory_limit": "120MB"})
    db.execute("CREATE TABLE raw_sales(brand TEXT, retailer TEXT, day DATE, units INT, shipped_sales DOUBLE,"
               " ordered_sales DOUBLE, load_id INT)")
    db.execute("CREATE TABLE raw_media(brand TEXT, retailer TEXT, day DATE, campaign TEXT, spend DOUBLE,"
               " attributed_sales DOUBLE, load_id INT)")
    db.execute("CREATE TABLE control_totals(brand TEXT, retailer TEXT, metric TEXT, value DOUBLE)")
    sales, media, control = [], [], []
    for b, (brand, scales) in enumerate(BRANDS.items()):
        for r, retailer in enumerate(RETAILERS):
            total_sales = total_spend = 0.0
            for d, day in enumerate(WEEK):
                units, shipped, ordered = _sales_row(scales[r], b, r, d)
                total_sales += shipped
                if not (brand == LATE_FEED[0] and retailer == LATE_FEED[1] and day in LATE_FEED[2]):
                    sales.append((brand, retailer, day, units, shipped, ordered, 1))
                for c, campaign in enumerate(("Sponsored search", "Display")):
                    spend = round(scales[r] * (190 - 60 * c + 9 * d + 4 * b), 2)
                    total_spend += spend
                    row = (brand, retailer, day, campaign, spend, round(spend * (3.6 - 0.9 * c + 0.1 * r), 2))
                    media.append((*row, 1))
                    if brand == RESENT_MEDIA[0] and retailer == RESENT_MEDIA[1] and day in RESENT_MEDIA[2]:
                        media.append((*row, 2))
            control.append((brand, retailer, "shipped_sales", round(total_sales, 2)))
            control.append((brand, retailer, "ad_spend", round(total_spend, 2)))
    db.executemany("INSERT INTO raw_sales VALUES (?,?,?,?,?,?,?)", sales)
    db.executemany("INSERT INTO raw_media VALUES (?,?,?,?,?,?,?)", media)
    db.executemany("INSERT INTO control_totals VALUES (?,?,?,?)", control)
    db.execute(VIEWS)
    return db


def reload_late_feed(db: duckdb.DuckDBPyConnection, brand: str) -> int:
    """The retailer's missing days arrive as a second load."""
    if brand != LATE_FEED[0]:
        return 0
    b = list(BRANDS).index(brand)
    r = RETAILERS.index(LATE_FEED[1])
    added = 0
    for day in LATE_FEED[2]:
        args = [brand, LATE_FEED[1], day]
        if db.execute("SELECT count(*) FROM raw_sales WHERE brand=? AND retailer=? AND day=?", args).fetchone()[0]:
            continue
        units, shipped, ordered = _sales_row(BRANDS[brand][r], b, r, WEEK.index(day))
        db.execute("INSERT INTO raw_sales VALUES (?,?,?,?,?,?,2)", [*args, units, shipped, ordered])
        added += 1
    return added
