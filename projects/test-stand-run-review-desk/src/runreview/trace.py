"""Build records in SQL: what is inside each unit, how it was inspected, and which design revision."""

import sqlite3
from functools import cache

SCHEMA = """
CREATE TABLE part(serial TEXT PRIMARY KEY, number TEXT, name TEXT, lot TEXT, rev TEXT, parent TEXT);
CREATE TABLE inspection(serial TEXT, step TEXT, measured TEXT, result TEXT);
CREATE TABLE release(number TEXT PRIMARY KEY, rev TEXT);
"""
RELEASED = {"IMP-200": "B", "BRG-310": "C", "SEL-120": "A", "HSG-050": "D", "ROT-100": "B"}
NEW_RELEASE = {"number": "BRG-310", "rev": "D", "note": "Made-up change: tighter bearing clearance."}


@cache
def _db():
    c = sqlite3.connect(":memory:", check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.executescript(SCHEMA)
    c.executemany("INSERT INTO release VALUES(?,?)", RELEASED.items())
    for n in range(1, 5):
        unit, rotor = f"TA-00{n}", f"RT-00{n}"
        bearing_lot = "BL-7" if n in (2, 4) else "BL-6"
        bearing_rev = "B" if n == 4 else "C"
        c.executemany("INSERT INTO part VALUES(?,?,?,?,?,?)", [
            (unit, "UNIT", "Turbine assembly", None, None, None),
            (rotor, "ROT-100", "Rotor group", None, "B", unit),
            (f"IM-{n}1", "IMP-200", "Turbine wheel", "IL-3", "B", rotor),
            (f"BR-{n}1", "BRG-310", "Journal bearing", bearing_lot, bearing_rev, rotor),
            (f"SL-{n}1", "SEL-120", "Shaft seal", "SE-2", "A", rotor),
            (f"HS-{n}1", "HSG-050", "Pressure housing", "HL-1", "D", unit),
        ])
        c.executemany("INSERT INTO inspection VALUES(?,?,?,?)", [
            (f"BR-{n}1", "Bearing clearance", "0.071 mm (0.050 to 0.075)" if n == 2 else "0.062 mm (0.050 to 0.075)", "pass"),
            (rotor, "Rotor balance", "G1.0 (limit G2.5)", "pass"),
            (f"HS-{n}1", "Pressure proof", "330 bar held 10 min", "pass"),
        ])
    c.commit()
    return c


TREE = """
WITH RECURSIVE tree(serial, depth, path) AS (
  SELECT serial, 0, serial FROM part WHERE serial = ?
  UNION ALL
  SELECT p.serial, t.depth + 1, t.path || '/' || p.serial FROM part p JOIN tree t ON p.parent = t.serial
)
SELECT p.serial, p.number, p.name, p.lot, p.rev, t.depth FROM tree t JOIN part p USING(serial) ORDER BY t.path
"""
TOP = """
WITH RECURSIVE up(serial, parent) AS (
  SELECT serial, parent FROM part WHERE lot = ?
  UNION ALL
  SELECT p.serial, p.parent FROM part p JOIN up ON p.serial = up.parent
)
SELECT DISTINCT serial FROM up WHERE parent IS NULL ORDER BY serial
"""


def units_with_lot(lot):
    return [r["serial"] for r in _db().execute(TOP, (lot,))]


def unit(serial, new_release=False):
    """The as-built tree of one unit; None when there is no such unit."""
    db = _db()
    released = {r["number"]: r["rev"] for r in db.execute("SELECT number, rev FROM release")}
    if new_release:
        released[NEW_RELEASE["number"]] = NEW_RELEASE["rev"]
    parts = [dict(r) for r in db.execute(TREE, (serial,))]
    if not parts or serial not in {r["serial"] for r in db.execute("SELECT serial FROM part WHERE parent IS NULL")}:
        return None
    for p in parts:
        p["released_rev"] = released.get(p["number"])
        p["stale"] = bool(p["released_rev"] and p["rev"] != p["released_rev"])
        p["inspections"] = [dict(r) for r in db.execute("SELECT step, measured, result FROM inspection WHERE serial = ?", (p["serial"],))]
        p["lot_also_in"] = [u for u in units_with_lot(p["lot"]) if u != serial] if p["lot"] else []
    return {"serial": serial, "parts": parts, "stale": [p["serial"] for p in parts if p["stale"]]}
