"""Crash a stream consumer part way through, restart it from its checkpoint, count the damage."""

import sqlite3

from .spec import Spec

TOTAL = 12_000
CRASH_AT = 9_137
ARRIVING_PER_SECOND = 200
PROCESSED_PER_SECOND = 1_000
RESTART_SECONDS = 20
SLA_SECONDS = 26
NAMES = ["A. Rivera", "J. Okafor", "M. Lindqvist", "S. Haddad"]
SENSORS = ["coolant-inlet-temp", "helium-pressure", "vibration", "neutron-flux-proxy"]


def readings(n: int = TOTAL):
    for i in range(n):
        yield (i, SENSORS[i % 4], round(280 + (i * 37 % 1000) / 10, 1), NAMES[i // 7 % 4])


def drill(s: Spec) -> dict:
    db = sqlite3.connect(":memory:")
    key = "PRIMARY KEY" if s.idempotent_writes else ""
    columns = f"seq INTEGER {key}, sensor TEXT, value REAL, operator_name TEXT"
    db.execute(f"CREATE TABLE silver({columns})")
    verb = "INSERT OR REPLACE" if s.idempotent_writes else "INSERT"
    insert = f"{verb} INTO silver VALUES (?,?,?,?)"
    rows = list(readings())
    checkpoint = CRASH_AT // s.checkpoint_every * s.checkpoint_every
    db.executemany(insert, rows[:CRASH_AT])
    db.executemany(insert, rows[checkpoint:])
    stored, distinct = db.execute("SELECT COUNT(*), COUNT(DISTINCT seq) FROM silver").fetchone()
    reread = CRASH_AT - checkpoint
    backlog = reread + RESTART_SECONDS * ARRIVING_PER_SECOND
    recovery = RESTART_SECONDS + backlog / (PROCESSED_PER_SECOND - ARRIVING_PER_SECOND)
    name = "'masked'" if s.pii_mask else "operator_name"
    sample = db.execute(
        f"SELECT seq, sensor, value, {name} FROM silver ORDER BY seq LIMIT 4"
    ).fetchall()
    db.close()
    missing = TOTAL - distinct
    duplicates = stored - distinct
    return {
        "records": TOTAL,
        "crash_at": CRASH_AT,
        "checkpoint": checkpoint,
        "reread": reread,
        "missing": missing,
        "duplicates": duplicates,
        "recovery_seconds": round(recovery, 1),
        "sla_seconds": SLA_SECONDS,
        "passed": missing == 0 and duplicates == 0 and recovery <= SLA_SECONDS,
        "analyst_view": [
            {"seq": r[0], "sensor": r[1], "value": r[2], "operator_name": r[3]} for r in sample
        ],
    }
