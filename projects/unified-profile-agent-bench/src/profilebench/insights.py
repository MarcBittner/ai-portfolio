import sqlite3
from pathlib import Path

from .data import CASES, ORDERS

HERE = Path(__file__).parent
INSIGHT_SQL = (HERE / "insights.sql").read_text()
SEGMENT_SQL = (HERE / "segment.sql").read_text()


def build(profiles: list[dict]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(
        "CREATE TABLE profile_link(record_id TEXT PRIMARY KEY, profile_id TEXT);"
        "CREATE TABLE sales_order(order_id TEXT, record_id TEXT, days_ago INT, total REAL, status TEXT, item TEXT);"
        "CREATE TABLE service_case(case_id TEXT, record_id TEXT, subject TEXT, is_open INT);"
    )
    db.executemany("INSERT INTO profile_link VALUES(?,?)", [(r["id"], p["id"]) for p in profiles for r in p["records"]])
    db.executemany("INSERT INTO sales_order VALUES(?,?,?,?,?,?)", ORDERS)
    db.executemany("INSERT INTO service_case VALUES(?,?,?,?)", CASES)
    db.execute("CREATE TABLE insight AS " + INSIGHT_SQL)
    return db


def rows(db: sqlite3.Connection, sql: str, args=()) -> list[dict]:
    return [dict(r) for r in db.execute(sql, args)]
