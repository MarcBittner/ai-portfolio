"""One in-memory DuckDB database for the demo, shared by all visitors."""

import datetime as dt

import duckdb

from . import data, migrate, pipeline


def load_source(db, tickets, sales):
    for table, rows in (("ticket", tickets), ("pos_sale", sales)):
        values = ",".join("(" + ",".join(f"'{v}'" for v in row) + ")" for row in rows)
        db.execute(f"INSERT INTO src.{table} VALUES {values}")


class Store:
    def __init__(self):
        self.reset()

    def reset(self):
        db = duckdb.connect(config={"threads": 1, "memory_limit": "128MB"})
        db.execute(pipeline.sql("schema.sql"))
        self.version, self.day = 0, data.FIRST_DAY - dt.timedelta(days=1)
        tickets, sales = [], []
        for _ in range(data.HISTORY_DAYS):
            self.day += dt.timedelta(days=1)
            t, s, self.version = data.day_rows(self.day, self.version)
            tickets += t
            sales += s
        load_source(db, tickets, sales)
        pipeline.run(db, self.day)
        db.execute(pipeline.sql("metrics.sql"))
        migrate.first_copy(db)
        self.db = db

    def open_next_day(self):
        """A new trading day in the sources, plus two refunds on the day before (changed rows, new row_version)."""
        refunds = self.db.execute(
            "SELECT ticket_id FROM src.ticket WHERE business_date = ? AND amount > 0 ORDER BY ticket_id LIMIT 2", [self.day]
        ).fetchall()
        for (ticket_id,) in refunds:
            self.version += 1
            self.db.execute("UPDATE src.ticket SET amount = 0, guests = 0, row_version = ? WHERE ticket_id = ?", [self.version, ticket_id])
        self.day += dt.timedelta(days=1)
        tickets, sales, self.version = data.day_rows(self.day, self.version)
        load_source(self.db, tickets, sales)

    def rows(self, query, params=None):
        cursor = self.db.execute(query, params)
        names = [c[0] for c in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]
