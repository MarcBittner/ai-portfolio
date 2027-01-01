"""40 made-up weeks with known answers, run through the same checks as last month.

Each clean week holds the look-alikes that must not raise an alarm. 18 weeks get one planted fault.
"""

import random
from datetime import datetime, timedelta

import duckdb

from . import checks, schema

PLANTED = ["copy_without_id", "names_differ", "too_far_apart", "cancelled_counted", "test_counted",
           "renewal_as_new", "other_brand_as_new", "refund_missing", "marketplace_customer"] * 2
# A renewal with no renewal mark whose first order is older than the shop's history: nothing in the
# data can show it is not new.
PLANTED[PLANTED.index("renewal_as_new", 9)] = "renewal_unmarked"


def _week(number, fault, rng):
    start = datetime(2026, 3, 2) + timedelta(weeks=number)
    orders, events, refunds = [], [], []

    def order(name, when, customer, **extra):
        orders.append({"name": name, "createdAt": when, "cancelledAt": None, "test": False,
                       "customer": customer, "brand": "A", "channel": "paid_social",
                       "salesChannel": "shop", "currentTotalPriceSet": 80.0, "totalRefundedSet": 0.0,
                       "productCost": 24.0, "shippingCost": 8.0, "paymentFee": 2.4,
                       "renewal": False} | extra)

    def send(name, when, new, **browser):
        server = ["A", "paid_social", "server", "Purchase", name, name, when, new]
        events.append(server)
        copy = server[:2] + ["browser"] + server[3:]
        copy[3] = browser.get("event_name", "Purchase")
        copy[4] = browser.get("event_id", name)
        copy[6] = when + timedelta(seconds=browser.get("after", 4))
        events.append(copy)

    for i in range(30):
        name, when = f"#{number}-{i}", start + timedelta(hours=rng.randrange(160))
        order(name, when, f"c{number}-{i}")
        send(name, when, True)
    # Look-alikes: a renewal not claimed as new, a cancelled order never sent, a copy 47 hours late,
    # a recorded refund after month end, and a marketplace order with no customer.
    order(f"#{number}-old", start - timedelta(days=30), f"r{number}")
    order(f"#{number}-renew", start + timedelta(days=1), f"r{number}", renewal=True)
    send(f"#{number}-renew", start + timedelta(days=1), False)
    order(f"#{number}-gone", start, f"g{number}", cancelledAt=start)
    order(f"#{number}-late", start, f"l{number}", totalRefundedSet=15.0)
    send(f"#{number}-late", start, True, after=47 * 3600)
    refunds.append((f"#{number}-late", start + timedelta(days=40), 15.0))
    order(f"#{number}-market", start, None, salesChannel="marketplace", channel="marketplace_ads")

    bad, when = f"#{number}-bad", start + timedelta(days=2)
    if fault in ("copy_without_id", "names_differ", "too_far_apart"):
        order(bad, when, f"b{number}")
        send(bad, when, True, **{"copy_without_id": {"event_id": None},
                                 "names_differ": {"event_name": "purchase"},
                                 "too_far_apart": {"after": 50 * 3600}}[fault])
    elif fault in ("cancelled_counted", "test_counted"):
        extra = {"cancelledAt": when} if fault == "cancelled_counted" else {"test": True}
        order(bad, when, f"b{number}", **extra)
        send(bad, when, True)
    elif fault in ("renewal_as_new", "other_brand_as_new"):
        order(f"#{number}-first", start - timedelta(days=60), f"b{number}",
              brand="A" if fault == "renewal_as_new" else "B")
        order(bad, when, f"b{number}", renewal=fault == "renewal_as_new")
        send(bad, when, True)
    elif fault == "renewal_unmarked":
        order(bad, when, f"b{number}")
        send(bad, when, True)
    elif fault == "refund_missing":
        order(bad, when, f"b{number}")
        refunds.append((bad, when + timedelta(days=35), 40.0))
    elif fault == "marketplace_customer":
        order(bad, when, f"b{number}", salesChannel="marketplace", channel="marketplace_ads")
    return orders, events, refunds


def run(seed=40):
    rng = random.Random(seed)
    faults = PLANTED + [None] * 22
    rng.shuffle(faults)
    con = duckdb.connect()
    schema.create(con)
    table = []
    for number, fault in enumerate(faults, start=1):
        orders, events, refunds = _week(number, fault, rng)
        for name, rows in (("orders", [list(o.values()) for o in orders]), ("events", events),
                           ("refunds", refunds)):
            con.execute(f"DELETE FROM {name}")
            if rows:
                con.executemany(f"INSERT INTO {name} VALUES ({','.join('?' * len(rows[0]))})", rows)
        found = sorted({f["kind"] for f in checks.run(con)})
        if fault is None:
            outcome = "false alarm" if found else "clean"
        elif not found:
            outcome = "missed"
        else:
            outcome = "caught" if found == [fault] else "wrong name"
        table.append({"week": number, "planted": fault, "found": found, "outcome": outcome})
    count = {o: sum(w["outcome"] == o for w in table) for o in ("caught", "missed", "false alarm")}
    return {"weeks": len(table), "planted": sum(1 for f in faults if f), "caught": count["caught"],
            "missed": count["missed"], "false_alarms": count["false alarm"], "table": table}
