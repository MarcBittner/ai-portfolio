import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from . import ledger, service

SCHEMA = Path(__file__).with_name("schema.sql")

PARTS = [  # part number, name, current revision, quantity per module, change order
    ("CG-2170", "Cell group", "C", 1, None),
    ("BB-114", "Busbar set", "B", 1, None),
    ("TB-090", "Thermal barrier", "A", 1, None),
    ("BMS-400", "Battery management board", "E", 1, "ECO-0042"),
]
LOTS = [  # lot, part, rev, supplier, certificate, status, version
    ("CG-7731", "CG-2170", "C", "Cell supplier", "COC-7731", "accepted", 1),
    ("CG-7802", "CG-2170", "C", "Cell supplier", "COC-7802", "accepted", 1),
    ("BB-2210", "BB-114", "B", "Metal shop", "COC-2210", "accepted", 2),
    ("FS-881", "BB-114", "B", "Metal shop", "COC-0881", "accepted", 2),
    ("TB-5520", "TB-090", "A", "Materials vendor", "COC-5520", "accepted", 1),
    ("TB-5541", "TB-090", "A", "Materials vendor", None, "awaiting_cert", 1),
    ("BMS-310", "BMS-400", "D", "Board assembler", "COC-0310", "accepted", 1),
    ("BMS-327", "BMS-400", "E", "Board assembler", "COC-0327", "accepted", 1),
]
STEPS = [
    (1, "Seat cell group in enclosure", "work", None, None),
    (2, "Torque busbar fasteners (Nm)", "torque", 8.5, 9.5),
    (3, "Fit thermal barrier", "work", None, None),
    (4, "Final inspection", "inspect", None, None),
]


@contextmanager
def connect():
    c = sqlite3.connect(os.environ.get("DB_PATH", "/tmp/traceability.db"), isolation_level=None, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    try:
        c.execute("BEGIN IMMEDIATE")
        try:
            yield c
        except service.Refused:
            c.execute("COMMIT")
            raise
        except BaseException:
            c.execute("ROLLBACK")
            raise
        c.execute("COMMIT")
    finally:
        c.close()


def seed(c: sqlite3.Connection) -> None:
    c.executemany("INSERT INTO parts VALUES (?,?,?,?,?)", PARTS)
    c.executemany("INSERT INTO lots VALUES (?,?,?,?,?,?,?)", LOTS)
    for serial in ("BM-0101", "BM-0102", "BM-0103", "BM-0104"):
        c.execute("INSERT INTO units (serial) VALUES (?)", (serial,))
        c.executemany("INSERT INTO steps (serial, seq, name, kind, lo, hi) VALUES (?,?,?,?,?,?)",
                      [(serial, *s) for s in STEPS])
    ledger.append(c, "system", "sample_data_loaded")
    for serial, lots, signed in (
        ("BM-0101", ("CG-7731", "BB-2210", "TB-5520", "BMS-327"), 4),
        ("BM-0102", ("CG-7731", "BB-2210", "TB-5520", "BMS-327"), 3),
        ("BM-0103", ("CG-7731", "BB-2210", "TB-5520", "BMS-327"), 1),
        ("BM-0104", ("CG-7802", "BB-2210", "BMS-327"), 1),
    ):
        for lot in lots:
            service.install(c, serial, lot, "TECH-14")
        for seq in range(1, signed + 1):
            service.sign(c, serial, seq, "QA-03" if seq == 4 else "TECH-14", 9.0 if seq == 2 else None)
    service.release(c, "BM-0101", "QA-03")
    service.sign(c, "BM-0103", 2, "TECH-22", 11.2)
    # One message already handled, so a resend of it has something to collide with.
    c.execute("INSERT INTO inbox VALUES ('SQ-150', '{}', 'applied', 1, 'Lot FS-881 is now accepted.')")


def reset() -> None:
    path = Path(os.environ.get("DB_PATH", "/tmp/traceability.db"))
    path.unlink(missing_ok=True)
    c = sqlite3.connect(path)
    c.executescript(SCHEMA.read_text())
    c.close()
    with connect() as c:
        seed(c)
