"""SQLite: the plant's log, orders, notes and setting table, and what each visitor changed."""
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from . import plant

SCHEMA = """
CREATE TABLE record(case_id TEXT, source TEXT, line_no INTEGER, at TEXT, line INTEGER, body TEXT);
CREATE INDEX record_key ON record(case_id, source, line);
CREATE TABLE procedure(doc TEXT, rev TEXT, line INTEGER, product TEXT, line_no INTEGER, kind TEXT, text TEXT,
                       effective TEXT, superseded TEXT, speed REAL);
CREATE TABLE machine(sid TEXT, case_id TEXT, puller REAL, order_id TEXT, revision TEXT, asked_ago REAL,
                     writes INTEGER, PRIMARY KEY(sid, case_id));
CREATE TABLE used(token TEXT PRIMARY KEY);
CREATE TABLE run(sid TEXT PRIMARY KEY, token TEXT, body TEXT);
"""


def connect(db: Path) -> sqlite3.Connection:
    return sqlite3.connect(db, timeout=10)


def create(db: Path) -> None:
    with closing(connect(db)) as con, con:
        con.executescript(SCHEMA)
        for case in plant.cases():
            for source, rows in plant.records(case).items():
                con.executemany("INSERT INTO record VALUES(?,?,?,?,?,?)", [
                    (case["id"], source, r["line_no"], r["at"].isoformat(), r["line"], json.dumps(r, default=str))
                    for r in rows])
        con.executemany(
            "INSERT INTO procedure VALUES(:doc,:rev,:line,:product,:line_no,:kind,:text,:effective,:superseded,:speed)",
            plant.procedures())
