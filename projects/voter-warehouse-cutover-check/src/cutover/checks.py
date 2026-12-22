"""The three checks that decide whether the warehouse can be cut over."""

import hashlib
import json
import sqlite3
from datetime import timedelta

from .warehouse import LAST_DAY, LOADER_VERSION, POLICY

FIXES = ("loader", "mask", "partition")
# BigQuery bills the bytes of the columns a query reads. SCALE turns the sample into a full-size estimate.
BYTES_PER_ROW = 34
SCALE = 1000

PARITY_SQL = """
WITH old AS (SELECT attempted_on, COUNT(*) AS n FROM old_contacts GROUP BY attempted_on),
     new AS (SELECT attempted_on, COUNT(*) AS n FROM new_{name} GROUP BY attempted_on)
SELECT old.attempted_on, old.n, COALESCE(new.n, 0)
FROM old LEFT JOIN new USING (attempted_on)
WHERE old.n <> COALESCE(new.n, 0)
ORDER BY old.attempted_on DESC
"""

DIFF_SQL = """
SELECT COUNT(*) FROM
  (SELECT attempt_id, voter_id, attempted_at, channel, result FROM old_contacts
   EXCEPT
   SELECT attempt_id, voter_id, attempted_at, channel, result FROM new_{name})
"""


def parity(db: sqlite3.Connection, fixed: bool) -> dict:
    name = "fixed" if fixed else "original"
    old = db.execute("SELECT COUNT(*) FROM old_contacts").fetchone()[0]
    new = db.execute(f"SELECT COUNT(*) FROM new_{name}").fetchone()[0]
    missing = db.execute(DIFF_SQL.format(name=name)).fetchone()[0]
    days = db.execute(PARITY_SQL.format(name=name)).fetchall()
    return {
        "passed": old == new and missing == 0,
        "old_rows": old,
        "new_rows": new,
        "missing_rows": missing,
        "days_off": len(days),
        "days": [{"day": d, "old": o, "new": n} for d, o, n in days[:5]],
        "loader": LOADER_VERSION[name],
    }


def access(db: sqlite3.Connection, fixed: bool) -> dict:
    view = "partner_voters_masked" if fixed else "partner_voters_open"
    columns = ", ".join(f"COUNT({c})" for c in POLICY["pii_columns"])
    counts = db.execute(f"SELECT {columns} FROM {view}").fetchone()
    cursor = db.execute(f"SELECT * FROM {view} ORDER BY voter_id LIMIT 3")
    keys = [c[0] for c in cursor.description]
    readable = dict(zip(POLICY["pii_columns"], counts))
    return {
        "passed": not any(readable.values()),
        "role": "partner_analyst",
        "view": view,
        "readable": readable,
        "sample": [dict(zip(keys, row)) for row in cursor.fetchall()],
    }


def cost(db: sqlite3.Connection, fixed: bool) -> dict:
    since = (LAST_DAY - timedelta(days=6)).isoformat()
    total = db.execute("SELECT COUNT(*) FROM old_contacts").fetchone()[0]
    in_window = db.execute("SELECT COUNT(*) FROM old_contacts WHERE attempted_on >= ?", (since,)).fetchone()[0]
    rows = in_window if fixed else total
    megabytes = round(rows * BYTES_PER_ROW * SCALE / 1_000_000)
    by_state = db.execute(
        "SELECT state, COUNT(*), ROUND(100.0 * SUM(result = 'talked') / COUNT(*), 1) "
        "FROM old_contacts WHERE attempted_on >= ? GROUP BY state ORDER BY state",
        (since,),
    ).fetchall()
    return {
        "passed": megabytes <= POLICY["dashboard_budget_mb"],
        "query": "Contact rate by state, last 7 days",
        "partitioned": fixed,
        "rows_read": rows * SCALE,
        "megabytes": megabytes,
        "budget_mb": POLICY["dashboard_budget_mb"],
        "result": [{"state": s, "attempts": n * SCALE, "talked_pct": p} for s, n, p in by_state],
    }


def report(db: sqlite3.Connection, fixes: set[str]) -> dict:
    checks = {
        "loader": parity(db, "loader" in fixes),
        "mask": access(db, "mask" in fixes),
        "partition": cost(db, "partition" in fixes),
    }
    return {"blockers": [k for k, v in checks.items() if not v["passed"]], "checks": checks}


def cutover_record(result: dict) -> dict:
    evidence = json.dumps(result["checks"], sort_keys=True)
    return {
        "data_as_of": LAST_DAY.isoformat(),
        "loader": result["checks"]["loader"]["loader"],
        "rows": result["checks"]["loader"]["new_rows"],
        "evidence_sha256": hashlib.sha256(evidence.encode()).hexdigest(),
    }


def trace(db: sqlite3.Connection, attempt_id: str, fixed: bool) -> dict | None:
    name = "fixed" if fixed else "original"
    old = db.execute(
        "SELECT voter_id, attempted_at, channel, result FROM old_contacts WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()
    if old is None:
        return None
    files = db.execute(
        "SELECT source_file FROM landed WHERE attempt_id = ? ORDER BY source_file", (attempt_id,)
    ).fetchall()
    loaded = db.execute(
        f"SELECT source_file, loader FROM new_{name} WHERE attempt_id = ?", (attempt_id,)
    ).fetchone()
    return {
        "attempt_id": attempt_id,
        "voter_id": old[0],
        "attempted_at": old[1],
        "channel": old[2],
        "result": old[3],
        "landed_in": [f for (f,) in files],
        "loaded_from": loaded[0] if loaded else None,
        "loader": loaded[1] if loaded else LOADER_VERSION[name],
    }


def example_dropped(db: sqlite3.Connection) -> str:
    return db.execute(
        "SELECT MAX(attempt_id) FROM old_contacts WHERE attempt_id NOT IN (SELECT attempt_id FROM new_original)"
    ).fetchone()[0]
