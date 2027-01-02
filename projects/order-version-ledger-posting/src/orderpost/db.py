"""The stand-in finance database: SQLite, one per run."""

import json
import sqlite3
from pathlib import Path

HERE = Path(__file__).parent
DATA = HERE / "data"


class Stop(Exception):
    """The program stops here, as if the machine went off."""


class Conn(sqlite3.Connection):
    stop_after: int | None = None  # tests and the count: stop at the write after this many

    def write(self, sql, args=()):
        self.stop_point()
        return self.execute(sql, args)

    def stop_point(self):
        if self.stop_after is not None:
            if self.stop_after == 0:
                self.stop_after = None
                raise Stop
            self.stop_after -= 1


def open_existing(path):
    conn = sqlite3.connect(path, factory=Conn, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA synchronous = OFF")
    return conn


def connect(path=":memory:", customers=None):
    conn = open_existing(path)
    for name in ("schema.sql", "triggers.sql"):
        conn.executescript((HERE / "sql" / name).read_text())
    for c in customers or json.loads((DATA / "customers.json").read_text()):
        add_customer(conn, c["id"], c["name"], c["tax_bp"])
    for i in json.loads((DATA / "items.json").read_text()):
        conn.execute("INSERT INTO item VALUES (?, ?, ?, ?, ?)",
                     (i["id"], i["name"], i["stock_unit"], i["unit_word"], i["cost_cents"]))
    return conn


def add_customer(conn, customer_id, name, tax_bp):
    conn.execute("INSERT INTO customer VALUES (?, ?, ?)", (customer_id, name, tax_bp))
