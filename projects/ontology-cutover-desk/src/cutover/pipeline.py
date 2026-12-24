"""Raw exports to ontology objects: SQL transforms with declared inputs, row checks and lineage."""
import sqlite3
from datetime import datetime

from .data import exports

TRANSFORMS = [
    {"name": "clean_roster", "inputs": ["raw_roster"], "output": "holder", "sql": """
CREATE TABLE holder AS
SELECT UPPER(TRIM(holder_id)) AS holder_id, name, unit, row_no FROM raw_roster"""},
    {"name": "check_property", "inputs": ["raw_property_book", "holder"], "output": "property_checked", "sql": """
CREATE TABLE property_checked AS
WITH typed AS (
  SELECT row_no, TRIM(serial) AS serial, nomenclature, category, unit, UPPER(TRIM(holder)) AS holder_id,
         parse_date(last_inventory) AS last_inventory, condition
  FROM raw_property_book),
ranked AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY serial ORDER BY last_inventory DESC) AS copy_no FROM typed)
SELECT r.*, CASE
    WHEN r.last_inventory IS NULL THEN 'date is not a date'
    WHEN h.holder_id IS NULL THEN 'holder is not on the roster'
    WHEN r.copy_no > 1 THEN 'serial listed twice'
  END AS reason
FROM ranked r LEFT JOIN holder h ON h.holder_id = r.holder_id"""},
    {"name": "build_item", "inputs": ["property_checked"], "output": "item", "sql": """
CREATE TABLE item AS
SELECT serial, nomenclature, category, unit, holder_id, last_inventory, condition, row_no
FROM property_checked WHERE reason IS NULL"""},
    {"name": "build_work_order", "inputs": ["raw_maintenance", "item"], "output": "work_order", "sql": """
CREATE TABLE work_order AS
SELECT w.order_id, w.serial, w.priority, parse_date(w.opened) AS opened, NULLIF(w.closed, '') AS closed, w.row_no
FROM raw_maintenance w JOIN item i ON i.serial = w.serial"""},
]

CHECKS = [
    ("Every inventory date parses", "property_book",
     "SELECT row_no, serial FROM property_checked WHERE reason = 'date is not a date'"),
    ("Every holder is on the roster", "property_book",
     "SELECT row_no, serial FROM property_checked WHERE reason = 'holder is not on the roster'"),
    ("Each serial appears once", "property_book",
     "SELECT row_no, serial FROM property_checked WHERE reason = 'serial listed twice'"),
    ("Every work order points at an item", "maintenance",
     "SELECT row_no, serial FROM raw_maintenance WHERE serial NOT IN (SELECT serial FROM item)"),
]

# field -> (source dataset, source column, transform)
LINEAGE = {
    "serial": ("property_book", "serial", "check_property"),
    "nomenclature": ("property_book", "nomenclature", "build_item"),
    "category": ("property_book", "category", "build_item"),
    "unit": ("property_book", "unit", "build_item"),
    "holder_id": ("property_book", "holder", "check_property"),
    "last_inventory": ("property_book", "last_inventory", "check_property"),
    "condition": ("property_book", "condition", "build_item"),
}


def parse_date(value):
    for fmt in ("%Y-%m-%d", "%d-%b-%y"):
        try:
            return datetime.strptime((value or "").strip(), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def build(seed: int = 7) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.create_function("parse_date", 1, parse_date)
    for name, rows in exports(seed).items():
        cols = list(rows[0])
        db.execute(f"CREATE TABLE raw_{name} (row_no INTEGER, {', '.join(cols)})")
        db.executemany(f"INSERT INTO raw_{name} VALUES ({', '.join('?' * (len(cols) + 1))})",
                       [[n, *[r[c] for c in cols]] for n, r in enumerate(rows, start=2)])
    for t in TRANSFORMS:
        db.execute(t["sql"])
    return db


def rows(db, sql: str, *args) -> list[dict]:
    return [dict(r) for r in db.execute(sql, args)]


def report(db) -> dict:
    def count(table):
        return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    return {
        "transforms": [{**t, "sql": t["sql"].strip(), "rows": count(t["output"])} for t in TRANSFORMS],
        "checks": [{"name": n, "source": s, "failed": rows(db, q)} for n, s, q in CHECKS],
        "quarantine": rows(db, "SELECT row_no, serial, reason FROM property_checked WHERE reason IS NOT NULL "
                               "ORDER BY row_no"),
    }


def lineage(db, serial: str, field: str) -> dict:
    dataset, column, transform = LINEAGE[field]
    obj = db.execute("SELECT * FROM item WHERE serial = ?", (serial,)).fetchone()
    raw = db.execute(f"SELECT {column} AS v FROM raw_{dataset} WHERE row_no = ?", (obj["row_no"],)).fetchone()
    sql = next(t["sql"].strip() for t in TRANSFORMS if t["name"] == transform)
    return {"field": field, "value": obj[field], "file": f"{dataset}.csv", "row": obj["row_no"], "column": column,
            "raw": raw["v"], "transform": transform, "sql": sql}
