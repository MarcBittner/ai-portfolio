"""Invented purchasing, invoice, catalog, account and support data, the same on every run."""
import datetime as dt
import random

TODAY = dt.date(2026, 12, 21)
DAYS = 182
LABS = ["Aster Therapeutics", "Birchline Bio", "Corvid Genomics", "Dunmore Cell Labs"]
SUPPLIERS = ["Helix Reagents", "Northbench Supply", "Quartzline Instruments", "Palisade Antibodies", "Frostway Freight"]
# (item, category, supplier index, list price, discount off list)
ITEMS = [
    ("Polymerase master mix", "Reagents", 0, 420.0, 0.18), ("Cell culture medium", "Reagents", 0, 96.0, 0.12),
    ("RNA extraction kit", "Reagents", 0, 610.0, 0.15), ("Pipette tips, case", "Consumables", 1, 145.0, 0.22),
    ("Nitrile gloves, case", "Consumables", 1, 118.0, 0.09), ("Well plates, case", "Consumables", 1, 230.0, 0.14),
    ("Benchtop centrifuge", "Equipment", 2, 6800.0, 0.11), ("Plate reader service", "Equipment", 2, 2400.0, 0.05),
    ("Primary antibody", "Antibodies", 3, 455.0, 0.08), ("Secondary antibody", "Antibodies", 3, 190.0, 0.10),
    ("Dry ice shipment", "Cold chain", 4, 85.0, 0.04), ("Ultra cold shipment", "Cold chain", 4, 340.0, 0.07),
]
NOTES = {
    "Late delivery": "The {item} order from {supplier} has not arrived and the bench run slipped.",
    "Damaged": "The {item} from {supplier} arrived warm or damaged and a replacement was requested.",
    "Wrong item": "{supplier} sent a different pack size than the {item} on the purchase order.",
    "Invoice question": "Finance asked why the {supplier} invoice for {item} differs from the purchase order.",
}
FEEDS = {
    "normal": "Today's load, all feeds arrived",
    "cents": "Supplier catalog sends one supplier's prices in cents",
    "missing_invoices": "Finance feed lost most of last week's invoices",
    "double_orders": "Yesterday's purchase orders arrived twice",
    "renamed_category": "Supplier renamed a product category",
    "stale_support": "Support desk export is two days old",
}


def generate():
    rng = random.Random(41)
    yesterday = TODAY - dt.timedelta(days=1)
    orders, invoices, tickets = [], [], []
    number = 40000
    for back in range(DAYS, 0, -1):
        day = TODAY - dt.timedelta(days=back)
        for _ in range(rng.randint(8, 12) if day.weekday() >= 5 else rng.randint(20, 28)):
            number += 1
            po = f"PO-{number}"
            lab = rng.choices(range(len(LABS)), weights=[34, 26, 24, 16])[0]
            item = rng.choices(range(len(ITEMS)), weights=[9, 12, 7, 14, 10, 9, 1, 1, 8, 7, 9, 5])[0]
            name, _, supplier, price, off = ITEMS[item]
            quantity = 1 if price > 1500 else rng.randint(1, 8)
            paid = round(price * (1 - off * rng.uniform(0.6, 1.2)), 2)
            approved = min(day + dt.timedelta(days=rng.choices([0, 1, 2, 4], [30, 40, 20, 10])[0]), yesterday)
            status = "cancelled" if rng.random() < 0.04 else "approved"
            orders.append((po, day, approved, lab, item, quantity, paid, status))
            billed = approved + dt.timedelta(days=2)
            if status == "approved" and billed <= yesterday:
                extra = round(rng.uniform(8, 60), 2) if rng.random() < 0.07 else 0
                invoices.append((po, billed, round(quantity * paid + extra, 2)))
            if rng.random() < (0.11 if supplier == 0 and back < 30 else 0.035):
                weights = [70, 10, 10, 10] if supplier == 0 else [25, 30, 20, 25]
                topic = rng.choices(list(NOTES), weights)[0]
                note = NOTES[topic].format(item=name.lower(), supplier=SUPPLIERS[supplier])
                opened = min(day + dt.timedelta(days=rng.randint(1, 6)), yesterday)
                tickets.append((f"T-{len(tickets) + 1:04d}", po, opened, lab, supplier, topic, note))
    return orders, invoices, tickets


def load(con, feed):
    if feed not in FEEDS:
        raise ValueError(f"unknown feed: {feed}")
    yesterday = TODAY - dt.timedelta(days=1)
    orders, invoices, tickets = generate()
    catalog = [(i, name, category, s, price) for i, (name, category, s, price, _) in enumerate(ITEMS)]
    if feed == "cents":
        catalog = [(i, n, c, s, p * 100 if s == 1 else p) for i, n, c, s, p in catalog]
    if feed == "renamed_category":
        catalog = [(i, n, "Reagent" if c == "Reagents" else c, s, p) for i, n, c, s, p in catalog]
    if feed == "missing_invoices":
        invoices = [row for n, row in enumerate(invoices) if row[1] < yesterday - dt.timedelta(days=9) or n % 4 == 0]
    if feed == "double_orders":
        orders = orders + [row for row in orders if row[1] == yesterday]
    checked = dt.datetime.combine(TODAY, dt.time(7))
    ages = {"purchasing": 2, "finance": 3, "supplier catalog": 5, "accounts": 6,
            "support desk": 52 if feed == "stale_support" else 2}
    tables = {
        "orders": (("po_id varchar, order_date date, approved_date date, lab_id int, item_id int, quantity int, "
                    "unit_price double, status varchar"), orders),
        "invoices": ("po_id varchar, invoice_date date, amount double", invoices),
        "tickets": (("ticket_id varchar, po_id varchar, opened date, lab_id int, supplier_id int, topic varchar, "
                     "note varchar"), tickets),
        "catalog": ("item_id int, item varchar, category varchar, supplier_id int, list_price double", catalog),
        "suppliers": ("supplier_id int, supplier varchar", list(enumerate(SUPPLIERS))),
        "accounts": ("lab_id int, lab varchar", list(enumerate(LABS))),
        "feed_loads": ("feed varchar, loaded_at timestamp, checked_at timestamp",
                       [(name, checked - dt.timedelta(hours=hours), checked) for name, hours in ages.items()]),
    }
    con.execute("create schema if not exists raw")
    for name, (columns, rows) in tables.items():
        con.execute(f"create or replace table raw.{name} ({columns})")
        # One multi-row insert per table: executemany is far slower in DuckDB.
        names = [c.split()[0] for c in columns.split(", ")]
        kinds = [c.split()[1] for c in columns.split(", ")]
        con.execute(f"insert into raw.{name} select " +
                    ", ".join(f"unnest(?::{kind}[]) as {n}" for n, kind in zip(names, kinds, strict=True)),
                    [list(column) for column in zip(*rows, strict=True)])
