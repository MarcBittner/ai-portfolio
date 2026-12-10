"""One day of synthetic query history for three warehouses, in a table shaped like a cloud
warehouse's account-usage query history, plus the learned per-query workload columns the
replay needs (work at the smallest size, serial fraction, memory footprint)."""

from __future__ import annotations

import random
import sqlite3
from dataclasses import dataclass

SCHEMA = """
CREATE TABLE warehouses (name TEXT PRIMARY KEY, size TEXT NOT NULL, auto_suspend INTEGER NOT NULL,
  purpose TEXT NOT NULL);
CREATE TABLE query_history (query_id TEXT PRIMARY KEY, warehouse_name TEXT NOT NULL,
  query_type TEXT NOT NULL, start_s REAL NOT NULL, execution_ms INTEGER NOT NULL,
  bytes_scanned INTEGER NOT NULL, work_xs_s REAL NOT NULL, serial_frac REAL NOT NULL,
  mem_units INTEGER NOT NULL);
"""

PROFILE_SQL = """SELECT COUNT(*) AS queries,
       ROUND(SUM(execution_ms) / 1000.0, 1) AS busy_s,
       ROUND(MIN(start_s) / 3600.0, 2) AS first_hour,
       ROUND(MAX(start_s) / 3600.0, 2) AS last_hour,
       MAX(mem_units) AS peak_mem_units,
       ROUND(AVG(serial_frac), 2) AS avg_serial_frac,
       ROUND(SUM(bytes_scanned) / 1e9, 1) AS gb_scanned
FROM query_history WHERE warehouse_name = :wh"""


@dataclass(frozen=True)
class Query:
    id: str
    start: float
    work: float
    serial: float
    mem: int


def _bi(rnd: random.Random) -> list[tuple]:
    out, t = [], 8 * 3600.0
    while t < 18 * 3600:
        for _ in range(rnd.randint(5, 10)):
            out.append(("SELECT", t + rnd.uniform(0, 20), rnd.uniform(1, 4),
                        rnd.uniform(0.85, 0.95), 2 if rnd.random() < 0.3 else 1))
        t += rnd.uniform(4, 9) * 60
    return out


def _adhoc(rnd: random.Random) -> list[tuple]:
    return [("SELECT", rnd.uniform(9, 17) * 3600, rnd.uniform(20, 90), rnd.uniform(0.3, 0.5),
             rnd.choice([1, 2, 3, 4])) for _ in range(26)]


def _etl(rnd: random.Random) -> list[tuple]:
    out, t = [], 2 * 3600.0
    for _ in range(36):
        out.append(("INSERT", t, rnd.uniform(400, 900), 0.05, rnd.choice([3, 4])))
        t += rnd.uniform(90, 160)
    return out


WAREHOUSES = [
    ("BI_DASHBOARDS", "LARGE", 600, "Dashboard tiles refreshed in bursts all business day",
     _bi),
    ("ADHOC_ANALYST", "MEDIUM", 3600, "A few analysts, a heavy query now and then", _adhoc),
    ("ETL_NIGHTLY", "MEDIUM", 60, "Nightly transform jobs, large joins, back to back", _etl),
]
CREDITS = {"XSMALL": 1, "SMALL": 2, "MEDIUM": 4, "LARGE": 8, "XLARGE": 16}


def exec_seconds(work: float, serial: float, mem: int, size: str) -> tuple[float, bool]:
    n = CREDITS[size]
    t = work * (serial + (1 - serial) / n)
    spills = mem > n
    return (t * 2.5 if spills else t), spills


def build(seed: int = 11) -> sqlite3.Connection:
    rnd = random.Random(seed)
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.executescript(SCHEMA)
    for name, size, suspend, purpose, gen in WAREHOUSES:
        con.execute("INSERT INTO warehouses VALUES (?,?,?,?)", (name, size, suspend, purpose))
        rows = sorted(gen(rnd), key=lambda r: r[1])
        for i, (qtype, start, work, serial, mem) in enumerate(rows):
            secs, _ = exec_seconds(work, serial, mem, size)
            con.execute("INSERT INTO query_history VALUES (?,?,?,?,?,?,?,?,?)",
                        (f"{name[:3]}-{i:04d}", name, qtype, round(start, 1), int(secs * 1000),
                         int(work * mem * 2.1e8), round(work, 2), round(serial, 3), mem))
    con.commit()
    return con


def warehouse(con: sqlite3.Connection, name: str) -> dict | None:
    r = con.execute("SELECT name, size, auto_suspend, purpose FROM warehouses WHERE name = ?",
                    (name,)).fetchone()
    return dict(zip(("name", "size", "auto_suspend", "purpose"), r, strict=True)) if r else None


def warehouses(con: sqlite3.Connection) -> list[dict]:
    names = [r[0] for r in con.execute("SELECT name FROM warehouses ORDER BY rowid")]
    return [warehouse(con, n) for n in names]


def queries(con: sqlite3.Connection, name: str) -> list[Query]:
    return [Query(*r) for r in con.execute(
        "SELECT query_id, start_s, work_xs_s, serial_frac, mem_units FROM query_history "
        "WHERE warehouse_name = ? ORDER BY start_s", (name,))]


def profile(con: sqlite3.Connection, name: str) -> dict:
    cur = con.execute(PROFILE_SQL, {"wh": name})
    return dict(zip([d[0] for d in cur.description], cur.fetchone(), strict=True))
