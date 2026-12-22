import os
import threading
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from . import orders

SCHEMA = Path(__file__).with_name("schema.sql").read_text()
# Reset drops the tables, so it must not overlap a worker step.
LOCK = threading.RLock()

ITEMS = [("POS-101", "Burgers", "Classic Cheeseburger", 950),
         ("POS-102", "Burgers", "Mushroom Swiss Burger", 1100),
         ("POS-201", "Chicken", "Crispy Chicken Sandwich", 1050),
         ("POS-301", "Sides", "Smoked Brisket Mac & Cheese", 725),
         ("POS-302", "Sides", "Waffle Fries", 395),
         ("POS-401", "Drinks", "Vanilla Shake", 525)]

# name, markup %, longest item name it accepts, rate-limit responses before it accepts a publish
CHANNELS = [("Web ordering", 0, 40, 0), ("Delivery marketplace", 15, 40, 1),
            ("Kiosk", 0, 40, 0), ("Menu board", 0, 24, 0)]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    with LOCK, connect() as c:
        c.execute(SCHEMA)
        for pos_id, category, name, price in ITEMS:
            c.execute("INSERT INTO items (pos_id, category, name, price_cents) VALUES (%s,%s,%s,%s)",
                      (pos_id, category, name, price))
        for row in CHANNELS:
            c.execute("INSERT INTO channels (name, markup_pct, name_limit, rate_limited_tries) VALUES (%s,%s,%s,%s)",
                      row)
        # Channels start in step with the menu, then the chicken price rises and is not published yet.
        c.execute("""INSERT INTO channel_menu (channel_id, item_id, name, price_cents, available)
                     SELECT ch.id, i.id, i.name, (i.price_cents * (100 + ch.markup_pct) + 50) / 100, true
                     FROM channels ch CROSS JOIN items i WHERE length(i.name) <= ch.name_limit""")
        c.execute("UPDATE items SET price_cents = 1150 WHERE pos_id = 'POS-201'")
        orders.receive(c, 1, "WEB-1042", [(1, 2, 950), (5, 1, 395)])
        orders.receive(c, 3, "KIOSK-311", [(2, 1, 1100), (6, 1, 525)])
        orders.receive(c, 2, "DM-88217", [(3, 1, 1208), (5, 1, 454)])
