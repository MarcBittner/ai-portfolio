import os
from datetime import datetime, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

# The demo runs on a fixed clock so "tomorrow 9am" always means the same thing.
NOW = datetime(2026, 3, 10, 8, 0)


def hours(n: float) -> datetime:
    return NOW + timedelta(hours=n)


LOADS = [
    ("LD-4821", "Redline Freight", "Marcus", "Dallas, TX", "Atlanta, GA", "Medical supplies",
     hours(30), "Shreveport, LA", hours(-9)),
    ("LD-5107", "Kestrel Transport", "Dana", "Chicago, IL", "Columbus, OH", "Grocery, chilled",
     hours(8), "Gary, IN", hours(-6)),
    ("LD-5344", "Blue Mesa Logistics", "Priya", "Los Angeles, CA", "Denver, CO", "Retail goods",
     hours(44), "Barstow, CA", hours(-11)),
    ("LD-5620", "Northgate Carriers", "Luis", "Memphis, TN", "Charlotte, NC", "Auto parts",
     hours(20), "Nashville, TN", hours(-7)),
]


def url() -> str:
    return os.environ["DATABASE_URL"]


def connect() -> psycopg.Connection:
    return psycopg.connect(url(), row_factory=dict_row, autocommit=True)


def reset() -> None:
    with connect() as c:
        c.execute(SCHEMA)
        for row in LOADS:
            c.execute("INSERT INTO loads (id, carrier, dispatcher, origin, destination, cargo, appointment, "
                      "last_city, last_seen) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", row)
