"""The first rows of the asked table as the reader would see them, by a real query on made-up rows."""

import sqlite3

LIMIT = 3


def quoted(name):
    return '"' + name.replace('"', '""') + '"'


def database(sample, shared_columns):
    """The repair orders, and the second table as the nightly job of the fourth choice would make it."""
    db = sqlite3.connect(":memory:")
    columns = sample["columns"]
    db.execute(f"CREATE TABLE repair_orders ({', '.join(map(quoted, columns))})")
    db.executemany(f"INSERT INTO repair_orders VALUES ({', '.join('?' * len(columns))})",
                   [[row[c] for c in columns] for row in sample["rows"]])
    db.execute(f"CREATE TABLE repair_orders_shared AS SELECT {', '.join(map(quoted, shared_columns))} "
               "FROM repair_orders ORDER BY order_id")
    return db


def preview(sample, shared_columns, table, visible, personal):
    """`table` is 'database.name'; `visible` are the columns the reader gets."""
    short = table.split(".", 1)[1]
    if not visible:
        return {"table": table, "columns": [], "rows": [], "sql": ""}
    db = database(sample, shared_columns)
    known = [row[1] for row in db.execute(f"PRAGMA table_info({quoted(short)})")]
    chosen = [c for c in known if c in visible]
    sql = f"SELECT {', '.join(chosen)} FROM {short} ORDER BY order_id LIMIT {LIMIT}"
    rows = db.execute(f"SELECT {', '.join(map(quoted, chosen))} FROM {quoted(short)} ORDER BY order_id "
                      f"LIMIT {LIMIT}").fetchall()
    db.close()
    return {"table": table, "columns": [{"name": c, "personal": c in personal} for c in chosen],
            "rows": [list(r) for r in rows], "sql": sql}
