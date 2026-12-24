"""An invented warehouse of a health-spending store, made from a fixed seed."""
from __future__ import annotations

import duckdb
import numpy as np

from .model import Column, Table

LINES, ORDERS, CUSTOMERS, PRODUCTS = 300_000, 100_000, 20_000, 4_000
SCALE = 500
SAMPLE_ROWS = {"fact_order_line": LINES, "fact_order": ORDERS, "fact_card_payment": ORDERS * 9 // 10, "dim_customer": CUSTOMERS + 1,
               "dim_product": PRODUCTS, "dim_date": 730}


def _table(name: str, columns: str, key: str | None, scale: int, loads: int, numeric_text: tuple[str, ...] = ()) -> Table:
    cols = tuple(Column(*c.strip().split(" ", 1)) for c in columns.split(";"))
    return Table(name, cols, key, scale, loads, numeric_text)


TABLES = {
    t.name: t
    for t in (
        _table("fact_order_line", "order_id BIGINT; order_date_key INT; customer_key INT; product_key INT; quantity INT; "
               "net_amount DECIMAL(12,2); is_eligible BIT", None, SCALE, 7),
        _table("fact_order", "order_id BIGINT; customer_key INT; order_date_key INT; payment_type VARCHAR(12); "
               "shipping_amount DECIMAL(9,2)", "order_id", SCALE, 7),
        _table("fact_card_payment", "payment_id BIGINT; order_id VARCHAR(24); card_type VARCHAR(8); approved_amount DECIMAL(12,2)",
               "payment_id", SCALE, 7, ("order_id",)),
        _table("dim_customer", "customer_key INT; state CHAR(2); plan_end_month INT; employer_key INT", "customer_key", SCALE, 7),
        _table("dim_product", "product_key INT; category VARCHAR(40); product_name VARCHAR(120)", "product_key", 1, 7),
        _table("dim_date", "order_date_key INT; year INT; month INT; quarter INT", "order_date_key", 1, 0),
    )
}

CURRENT = {
    "fact_order_line": "HASH(customer_key)",
    "fact_order": "HASH(customer_key)",
    "fact_card_payment": "HASH(order_id)",
    "dim_customer": "HASH(customer_key)",
    "dim_product": "ROUND_ROBIN",
    "dim_date": "ROUND_ROBIN",
}

QUERIES = [
    ("Eligible sales by category and month", 250, """SELECT d.year, d.month, p.category, SUM(l.net_amount) AS sales
FROM fact_order_line l
JOIN dim_product p ON p.product_key = l.product_key
JOIN dim_date d ON d.order_date_key = l.order_date_key
WHERE l.is_eligible = 1
GROUP BY d.year, d.month, p.category"""),
    ("Margin by payment type", 90, """SELECT o.payment_type, SUM(l.net_amount) AS sales, COUNT(DISTINCT o.order_id) AS orders
FROM fact_order o
JOIN fact_order_line l ON l.order_id = o.order_id
GROUP BY o.payment_type"""),
    ("Card payments against orders", 60, """SELECT c.card_type, o.payment_type, SUM(c.approved_amount) AS approved
FROM fact_order o
JOIN fact_card_payment c ON c.order_id = o.order_id
GROUP BY c.card_type, o.payment_type"""),
    ("Spend by month the plan ends", 40, """SELECT c.plan_end_month, d.month, SUM(l.net_amount) AS sales
FROM fact_order_line l
JOIN dim_customer c ON c.customer_key = l.customer_key
JOIN dim_date d ON d.order_date_key = l.order_date_key
GROUP BY c.plan_end_month, d.month"""),
    ("Customers due for a refill", 14, """SELECT l.customer_key, l.product_key, MAX(l.order_date_key) AS last_order
FROM fact_order_line l
WHERE l.customer_key > 0
GROUP BY l.customer_key, l.product_key"""),
]

CATEGORIES = ["First aid", "Eye care", "Pain relief", "Sun care", "Sleep", "Baby", "Skin", "Allergy", "Monitors", "Mobility", "Dental", "Digestive"]


def build(con: duckdb.DuckDBPyConnection, guest_share: float) -> None:
    """Guests all get customer_key -1, the way a warehouse books a sale without an account."""
    rng = np.random.default_rng(20260107)
    days = np.arange(np.datetime64("2025-01-01"), np.datetime64("2027-01-01"))
    month = days.astype("datetime64[M]").astype(int) % 12 + 1
    year = days.astype("datetime64[Y]").astype(int) + 1970
    date_key = (year * 10000 + month * 100 + (days - days.astype("datetime64[M]")).astype(int) + 1).astype(np.int32)
    weight = np.where(month == 12, 2.4, 1.0)  # balances expire at the end of the year

    order_id = 700_000_000 + np.arange(ORDERS, dtype=np.int64) * 3
    order_customer = rng.integers(1, CUSTOMERS + 1, ORDERS).astype(np.int32)
    order_customer[rng.permutation(ORDERS)[: int(ORDERS * guest_share)]] = -1
    order_date = date_key[rng.choice(len(days), ORDERS, p=weight / weight.sum())]
    pay = rng.choice(np.array(["FSA", "HSA", "CREDIT", "MIXED"], dtype=object), ORDERS, p=[0.46, 0.27, 0.19, 0.08])

    of = np.concatenate([np.arange(ORDERS), rng.integers(0, ORDERS, LINES - ORDERS)])
    rank = 1.0 / (np.arange(PRODUCTS) + 12) ** 0.85
    product = (rng.choice(PRODUCTS, LINES, p=rank / rank.sum()) + 1).astype(np.int32)

    frames = {
        "fact_order_line": {
            "order_id": order_id[of], "order_date_key": order_date[of], "customer_key": order_customer[of], "product_key": product,
            "quantity": rng.integers(1, 4, LINES).astype(np.int32), "net_amount": np.round(rng.gamma(2.2, 14, LINES), 2),
            "is_eligible": (product % 9 != 0).astype(np.int8),
        },
        "fact_order": {
            "order_id": order_id, "customer_key": order_customer, "order_date_key": order_date, "payment_type": pay,
            "shipping_amount": np.where(rng.random(ORDERS) < 0.6, 0.0, 6.95),
        },
    }
    paid = np.sort(rng.permutation(ORDERS)[: SAMPLE_ROWS["fact_card_payment"]])
    card_order = order_id[paid].astype(str).astype(object)
    # Some terminals send their own reference where the order number belongs.
    odd = rng.permutation(len(paid))[: len(paid) // 400]
    card_order[odd] = [f"POS-{n:07d}" for n in range(len(odd))]
    frames["fact_card_payment"] = {
        "payment_id": np.arange(len(paid), dtype=np.int64) + 1, "order_id": card_order,
        "card_type": np.where(pay[paid] == "HSA", "HSA", "FSA").astype(object), "approved_amount": np.round(rng.gamma(3, 28, len(paid)), 2),
    }
    who = np.concatenate([[-1], np.arange(1, CUSTOMERS + 1)]).astype(np.int32)
    states = np.array(["TX", "CA", "NY", "FL", "IL", "OH", "PA", "GA", "NC", "MI"], dtype=object)
    frames["dim_customer"] = {
        "customer_key": who, "state": rng.choice(states, len(who)),
        "plan_end_month": np.where(rng.random(len(who)) < 0.7, 12, rng.integers(1, 12, len(who))).astype(np.int32),
        "employer_key": rng.integers(1, 900, len(who)).astype(np.int32),
    }
    keys = np.arange(1, PRODUCTS + 1, dtype=np.int32)
    frames["dim_product"] = {
        "product_key": keys, "category": np.array(CATEGORIES, dtype=object)[keys % len(CATEGORIES)],
        "product_name": np.array([f"Item {k}" for k in keys], dtype=object),
    }
    frames["dim_date"] = {"order_date_key": date_key, "year": year.astype(np.int32), "month": month.astype(np.int32),
                          "quarter": ((month + 2) // 3).astype(np.int32)}
    for name, frame in frames.items():
        con.register("frame", frame)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM frame")
        con.unregister("frame")
