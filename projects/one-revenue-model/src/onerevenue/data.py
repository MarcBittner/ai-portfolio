"""Invented sales data for six months, seeded so every run is the same."""

import datetime as dt
import random
from decimal import Decimal

MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]
START, END = dt.date(2026, 6, 1), dt.date(2026, 11, 30)
RETAILERS = ["Grocer North", "Club Warehouse", "Pharmacy Chain"]

SCHEMA = {
    "store_orders": "order_id varchar, ordered_at timestamp, gross_usd decimal(12,2), discount_usd decimal(12,2), "
                    "tax_usd decimal(12,2), shipping_usd decimal(12,2), is_test boolean, batch varchar",
    "market_orders": "order_id varchar, ordered_at timestamp, gross_usd decimal(12,2), fee_usd decimal(12,2), "
                     "batch varchar",
    "erp_invoices": "invoice_id varchar, retailer varchar, invoice_date date, amount_usd decimal(12,2), "
                    "deduction_usd decimal(12,2), batch varchar",
    "refunds": "refund_id varchar, channel varchar, refund_date date, amount_usd decimal(12,2), batch varchar",
    "retail_sellthrough": "retailer varchar, week_start date, shelf_sales_usd decimal(12,2), batch varchar",
    "ad_spend": "month varchar, spend_usd decimal(12,2)",
}


def money(value: float) -> Decimal:
    return Decimal(f"{value:.2f}")


def generate() -> dict[str, list[tuple]]:
    rnd = random.Random(11)
    rows: dict[str, list[tuple]] = {t: [] for t in SCHEMA}
    day, n = START, 0
    while day <= END:
        batch = f"load {day.isoformat()}"
        growth = 1 + (day - START).days / 400
        for _ in range(int(14 * growth)):
            n += 1
            gross = money(rnd.choice([39.99, 59.99, 79.99, 119.97]))
            at = dt.datetime.combine(day, dt.time(rnd.randrange(7, 23), rnd.randrange(60)))
            test = rnd.random() < 0.012
            discount = money(float(gross) * rnd.choice([0, 0, 0.1, 0.2]))
            rows["store_orders"].append((f"S{n:05d}", at, gross, discount, money(float(gross) * 0.07),
                                         money(rnd.choice([0, 0, 5.95])), test, batch))
            if not test and rnd.random() < 0.05:
                rows["refunds"].append((f"R{n:05d}", "online store", min(day + dt.timedelta(rnd.randrange(8)), END),
                                        gross - discount, batch))
        for _ in range(int(7 * growth)):
            n += 1
            gross = money(rnd.choice([44.99, 64.99, 84.99]))
            at = dt.datetime.combine(day, dt.time(rnd.randrange(24), rnd.randrange(60)))
            rows["market_orders"].append((f"M{n:05d}", at, gross, money(float(gross) * 0.15), batch))
            if rnd.random() < 0.03:
                rows["refunds"].append((f"R{n:05d}", "marketplace", min(day + dt.timedelta(rnd.randrange(8)), END),
                                        gross, batch))
        if day.weekday() == 0:
            for i, retailer in enumerate(RETAILERS):
                amount = rnd.uniform(5200, 8200) * growth
                rows["erp_invoices"].append((f"INV-{day:%m%d}-{i}", retailer, day, money(amount),
                                             money(amount * rnd.uniform(0.06, 0.13)), batch))
                rows["retail_sellthrough"].append((retailer, day, money(amount * rnd.uniform(1.28, 1.55)), batch))
        day += dt.timedelta(1)
    rows["ad_spend"] = [(m, money(9000 + 700 * i)) for i, m in enumerate(MONTHS)]
    return rows
