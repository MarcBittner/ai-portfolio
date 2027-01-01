"""Reads the CSV exports into SQLite and hands back what the other modules ask about."""

import csv
import io
import sqlite3
from pathlib import Path

DATA = Path(__file__).parent / "data"
TABLES = {
    "items": ("Item Number", "Description", "Manufacturer", "Manufacturer Part Number", "Role",
              "Unit Price USD", "Lead Time Weeks", "On Hand"),
    "work_orders": ("Work Order", "Serial Number", "Build Date", "Station", "Status"),
    "issues": ("Work Order", "Item Number", "Lot", "Quantity"),
    "scans": ("Serial Number", "Item Number", "Lot"),
    "spares": ("Sales Order", "Ship Date", "Serial Number", "Item Number", "Lot", "Quantity"),
    "readings": ("Serial Number", "Check Date", "Load Percent", "Above Neighbours C"),
    "report": ("Serial Number", "Found On", "Load Percent", "Above Neighbours C", "Note"),
    "safety_file": ("Line", "Subject", "Value"),
    "rates": ("Rate", "Value"),
    "bench": ("Item Number", "Tightening ft-lb", "Joint", "Rounds", "Before uOhm", "After uOhm"),
}


class Records:
    def __init__(self, db):
        def rows(table):
            return [dict(r) for r in db.execute(f'SELECT * FROM "{table}" ORDER BY rowid')]

        self.items = {r["Item Number"]: r for r in rows("items")}
        self.cabinets = {r["Serial Number"]: r for r in rows("work_orders")}
        role = {k: v["Role"] for k, v in self.items.items()}
        self.issued = {}
        for r in rows("issues"):
            self.issued.setdefault(r["Work Order"], []).append((role[r["Item Number"]], r["Lot"]))
        self.scans = {r["Serial Number"]: (role[r["Item Number"]], r["Lot"]) for r in rows("scans")}
        self.spares = [r | {"role": role[r["Item Number"]]} for r in rows("spares")]
        self.readings = {}
        for r in rows("readings"):
            self.readings.setdefault(r["Serial Number"], []).append(
                (r["Check Date"], int(r["Load Percent"]), float(r["Above Neighbours C"])))
        report = rows("report")
        self.report = report[0] if report else None
        self.safety = rows("safety_file")
        self.rates = {r["Rate"]: float(r["Value"]) for r in rows("rates")}
        self.bench = rows("bench")

    def item(self, role):
        return next(v for v in self.items.values() if v["Role"] == role)


def load(files):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    for table, columns in TABLES.items():
        db.execute(f'CREATE TABLE "{table}" ({", ".join(f"{chr(34)}{c}{chr(34)}" for c in columns)})')
        reader = csv.DictReader(io.StringIO(files.get(table, "")))
        marks = ",".join("?" * len(columns))
        db.executemany(f'INSERT INTO "{table}" VALUES ({marks})',
                       [[row.get(c, "") for c in columns] for row in reader])
    records = Records(db)
    db.close()
    return records


def load_report(name):
    return load({p.stem: p.read_text() for p in (DATA / name).glob("*.csv")})
