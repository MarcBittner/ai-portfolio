import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import sim

SCHEMA = Path(__file__).with_name("schema.sql").read_text()

SUBSCRIBERS = [
    ("Harbor Mutual Insurance", "insurer", "whsec_demo_harbor", ["Juniper Freight", "Mesa Haulers", "Tamarack Lines"]),
    ("Quickpay Factoring", "factor", "whsec_demo_quickpay", ["Juniper Freight"]),
]


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset() -> None:
    with connect() as c:
        c.execute(SCHEMA)
        for provider, spec in sim.SPECS.items():
            c.execute("INSERT INTO adapters VALUES (%s,%s,true,1)", (provider, Jsonb(spec)))
        c.execute("INSERT INTO adapters VALUES ('NorthAxle',%s,false,0)", (Jsonb(sim.DRAFT),))
        for s in SUBSCRIBERS:
            c.execute("INSERT INTO subscribers (name, kind, secret, consented) VALUES (%s,%s,%s,%s)", s)
