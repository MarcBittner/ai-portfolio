"""Loads a world into SQLite and runs the queries in sql/."""

import sqlite3
from pathlib import Path

SQL = Path(__file__).parent / "sql"
SCHEMA = """
CREATE TABLE bills (bill_no TEXT, sent_day TEXT, received_day TEXT, test_day TEXT, insurer TEXT, site TEXT,
                    test TEXT, billed INTEGER, addition TEXT);
CREATE TABLE answers (answer_id INTEGER PRIMARY KEY, bill_no TEXT, arrived_day TEXT, decided_day TEXT, kind TEXT,
                      billed INTEGER, allowed INTEGER, paid INTEGER);
CREATE TABLE reductions (answer_id INTEGER, grp TEXT, reason INTEGER, amount INTEGER);
CREATE INDEX answers_bill ON answers (bill_no);
CREATE INDEX reductions_answer ON reductions (answer_id);
"""


def query(name):
    return (SQL / f"{name}.sql").read_text()


def load(world):
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(SCHEMA)
    db.executemany("INSERT INTO bills VALUES (?,?,?,?,?,?,?,?,?)", world.bills)
    db.executemany("INSERT INTO answers VALUES (?,?,?,?,?,?,?,?)", world.answers)
    db.executemany("INSERT INTO reductions VALUES (?,?,?,?)", world.reductions)
    db.commit()
    return db


def snapshot(db, day, n):
    """Writes the table `state`: every bill as it stood on the morning of `day`."""
    db.execute("DROP TABLE IF EXISTS state")
    db.execute("CREATE TEMP TABLE state AS " + query("state") + " SELECT * FROM state_now", {"day": day, "n": n})
    db.execute("CREATE INDEX temp.state_look ON state (insurer, test)")


def held_lines(db, day):
    return db.execute(query("held"), {"day": day}).fetchone()[0]


def literal(sql, params):
    """The query with its values written in, for reading. The page runs it with bound values."""
    for key, value in params.items():
        sql = sql.replace(f":{key}", f"'{value}'" if isinstance(value, str) else str(value))
    return sql
