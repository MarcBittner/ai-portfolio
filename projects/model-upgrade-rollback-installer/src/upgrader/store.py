"""The customer's database: a real SQLite database per run, filled with synthetic patients."""

from __future__ import annotations

import hashlib
import random
import sqlite3

from .model import UMOL_PER_MGDL, risk


def create(site: dict) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", isolation_level=None)
    db.executescript(
        "CREATE TABLE patients (id INTEGER PRIMARY KEY, age INTEGER NOT NULL, creatinine REAL NOT NULL, creatinine_unit TEXT NOT NULL,"
        " prior_admits INTEGER NOT NULL, hba1c REAL);"
        "CREATE TABLE scores (patient_id INTEGER NOT NULL, version TEXT NOT NULL, risk REAL NOT NULL, PRIMARY KEY (patient_id, version));"
        "CREATE TABLE deployment (key TEXT PRIMARY KEY, value TEXT NOT NULL);")
    rng = random.Random(site["name"])
    unit = site["creatinine_unit"]
    rows = []
    for i in range(1, site["patients"] + 1):
        creat = max(0.4, rng.lognormvariate(0.0, 0.35))
        rows.append((i, int(min(95, max(18, rng.gauss(62, 15)))), round(creat * (UMOL_PER_MGDL if unit == "umol/L" else 1), 2), unit,
                     min(6, int(rng.expovariate(1.4))), round(rng.gauss(6.2, 0.9), 1) if rng.random() < 0.7 else None))
    db.execute("BEGIN")
    db.executemany("INSERT INTO patients VALUES (?,?,?,?,?,?)", rows)
    db.executemany("INSERT INTO scores VALUES (?,?,?)",
                   ((r[0], site["installed"], round(risk(site["installed"], r[1], r[2], r[3], r[4], r[5])[0], 6)) for r in rows))
    db.execute("INSERT INTO deployment VALUES ('active_version', ?)", (site["installed"],))
    db.execute("COMMIT")
    return db


def fingerprint(db: sqlite3.Connection) -> str:
    """Hash of the schema and every row, so "rolled back" is something we can check and not just claim."""
    h = hashlib.sha256()
    for name, in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall():
        h.update(name.encode())
        h.update(repr(db.execute(f"PRAGMA table_info({name})").fetchall()).encode())
        for row in db.execute(f"SELECT * FROM {name} ORDER BY 1, 2"):
            h.update(repr(row).encode())
    return h.hexdigest()[:16]


def active_version(db: sqlite3.Connection) -> str:
    return db.execute("SELECT value FROM deployment WHERE key='active_version'").fetchone()[0]


def old_version_query(db: sqlite3.Connection, version: str) -> int:
    return db.execute("SELECT COUNT(*) FROM patients p JOIN scores s ON s.patient_id = p.id AND s.version = ?", (version,)).fetchone()[0]
