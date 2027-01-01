"""A tiny shop written by hand, so each rule has an answer you can work out on paper."""

from datetime import datetime

import duckdb

from nextdollar import schema


def shop(orders=(), events=(), refunds=()):
    con = duckdb.connect()
    schema.create(con)
    for o in orders:
        row = {
            "name": "#1", "createdAt": datetime(2026, 12, 2), "cancelledAt": None, "test": False,
            "customer": "c1", "brand": "A", "channel": "video", "salesChannel": "shop",
            "currentTotalPriceSet": 100.0, "totalRefundedSet": 0.0, "productCost": 30.0,
            "shippingCost": 8.0, "paymentFee": 3.0, "renewal": False,
        } | o
        con.execute(f"INSERT INTO orders VALUES ({','.join('?' * len(row))})", list(row.values()))
    for e in events:
        row = {
            "brand": "A", "channel": "paid_social", "source": "server", "event_name": "Purchase",
            "event_id": "x1", "order_name": "#1", "event_time": datetime(2026, 12, 2),
            "new_customer": True,
        } | e
        con.execute(f"INSERT INTO events VALUES ({','.join('?' * len(row))})", list(row.values()))
    for r in refunds:
        con.execute("INSERT INTO refunds VALUES (?,?,?)", list(r))
    return con
