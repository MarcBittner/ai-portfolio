"""A made-up order file: the last good one, and today's, with its faults put in on purpose."""

import csv

HEADER = ["order_id", "cust", "region", "amount", "email", "paid_on"]
RULES = {"no_empty": ["email"]}


def row(i):
    region = ("north", "south", "east", "west")[i % 4]
    return [f"A-{i:05d}", f"C{i * 7 % 311:04d}", region, f"{(i * 37 % 900) + 10}.50", f"buyer{i}@example.org",
            f"2026-12-{i % 28 + 1:02d}"]


def write(folder):
    old = [row(i) for i in range(1, 1001)]
    new = [r.copy() for r in old] + [row(i) for i in range(1001, 1199)]
    for r in new:
        r[2] = r[2].upper()
    new[1106][3] = "12,50"
    for i in (1011, 1050, 1150):
        new[i][4] = ""
    new += [new[4].copy(), new[1100].copy()]
    new_header = ["order_id", "customer_id", "sales_region", "amount", "email", "paid_on"]
    for name, header, rows in (("orders.csv", HEADER, old), ("orders_today.csv", new_header, new)):
        with open(folder / name, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
