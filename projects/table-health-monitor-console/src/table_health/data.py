"""Seeded, invented warehouse metrics in an in-memory SQLite database."""
import random
import sqlite3
from datetime import date, timedelta

START = date(2026, 10, 19)
DAYS = 49
SEGMENTS = ("NA", "EU", "APAC")

# (table, metric, aggregate over segments, unit, base per segment, noise)
METRICS = [
    ("orders", "row_count", "sum", "rows", {"NA": 6200, "EU": 4100, "APAC": 2300}, 0.03),
    ("orders", "email_null_rate", "avg", "%", {"NA": 1.2, "EU": 1.4, "APAC": 1.6}, 0.06),
    ("payments", "row_count", "sum", "rows", {"NA": 5900, "EU": 3900, "APAC": 2100}, 0.03),
    ("payments", "avg_amount", "avg", "USD", {"NA": 64.0, "EU": 58.0, "APAC": 49.0}, 0.03),
    ("signups", "row_count", "sum", "rows", {"NA": 900, "EU": 650, "APAC": 400}, 0.05),
    ("signups", "freshness_hours", "avg", "h", {"NA": 2.0, "EU": 2.2, "APAC": 2.4}, 0.06),
    ("shipments", "row_count", "sum", "rows", {"NA": 4800, "EU": 3300, "APAC": 1700}, 0.03),
    ("shipments", "late_rate", "avg", "%", {"NA": 4.0, "EU": 4.5, "APAC": 6.0}, 0.06),
]

WEEKDAY_FACTOR = (1.0, 1.02, 1.03, 1.02, 0.98, 0.78, 0.72)

# (table, metric, day index, segment, multiplier): the planted incidents
INCIDENTS = [
    ("orders", "row_count", 41, "EU", 0.28),
    ("orders", "email_null_rate", 44, "APAC", 7.5),
    ("payments", "avg_amount", 36, "NA", 1.65),
    ("signups", "row_count", 43, "NA", 2.9),
    ("signups", "freshness_hours", 47, "EU", 5.0),
    ("shipments", "late_rate", 40, "APAC", 3.2),
]


def day_label(i: int) -> str:
    return (START + timedelta(days=i)).isoformat()


def build() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute(
        "CREATE TABLE metric (tbl TEXT, name TEXT, agg TEXT, unit TEXT, PRIMARY KEY (tbl, name))"
    )
    db.execute(
        "CREATE TABLE daily (tbl TEXT, name TEXT, day INTEGER, segment TEXT, value REAL,"
        " PRIMARY KEY (tbl, name, day, segment))"
    )
    rng = random.Random(20261220)
    hits = {(t, m, d, s): k for t, m, d, s, k in INCIDENTS}
    for tbl, name, agg, unit, base, noise in METRICS:
        db.execute("INSERT INTO metric VALUES (?,?,?,?)", (tbl, name, agg, unit))
        for d in range(DAYS):
            wd = (START + timedelta(days=d)).weekday()
            for seg in SEGMENTS:
                seasonal = WEEKDAY_FACTOR[wd] if unit == "rows" else 1.0
                v = base[seg] * seasonal * (1 + rng.gauss(0, noise))
                v *= hits.get((tbl, name, d, seg), 1.0)
                db.execute("INSERT INTO daily VALUES (?,?,?,?,?)", (tbl, name, d, seg, round(v, 3)))
    db.commit()
    return db


def series(db: sqlite3.Connection, tbl: str, name: str) -> list[float]:
    agg = db.execute("SELECT agg FROM metric WHERE tbl=? AND name=?", (tbl, name)).fetchone()
    if agg is None:
        raise KeyError(f"{tbl}.{name}")
    fn = "SUM" if agg[0] == "sum" else "AVG"
    rows = db.execute(
        f"SELECT day, {fn}(value) FROM daily WHERE tbl=? AND name=? GROUP BY day ORDER BY day",
        (tbl, name),
    ).fetchall()
    return [v for _, v in rows]


def segment_series(db: sqlite3.Connection, tbl: str, name: str) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    rows = db.execute(
        "SELECT segment, value FROM daily WHERE tbl=? AND name=? ORDER BY segment, day", (tbl, name)
    ).fetchall()
    for seg, v in rows:
        out.setdefault(seg, []).append(v)
    return out


def metric_info(db: sqlite3.Connection) -> list[dict]:
    return [
        {"table": t, "metric": n, "agg": a, "unit": u}
        for t, n, a, u in db.execute("SELECT tbl, name, agg, unit FROM metric ORDER BY rowid")
    ]
