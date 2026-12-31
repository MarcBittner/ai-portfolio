"""Readings table. Aurora PostgreSQL in the deployed stack; SQLite stands in for it in the sandbox."""
import sqlite3

SCHEMA = "CREATE TABLE IF NOT EXISTS reading (gauge TEXT, hour INTEGER, stage_ft REAL, rain_in REAL)"
INSERT = "INSERT INTO reading VALUES (?, ?, ?, ?)"


def connect() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.execute(SCHEMA)
    return db


def save(db: sqlite3.Connection, gauge: str, rows: list[tuple[float, float]]) -> int:
    db.executemany(INSERT, [(gauge, hour, stage, rain) for hour, (stage, rain) in enumerate(rows)])
    return len(rows)


def stages(db: sqlite3.Connection, gauge: str) -> list[float]:
    cursor = db.execute("SELECT stage_ft FROM reading WHERE gauge = ? ORDER BY hour", (gauge,))
    return [row[0] for row in cursor]
