"""Restore a backup into an empty database and compare it with the manifest written when it was taken.

The restore and the comparison really run (SQLite). The duration is modelled from the environment's stated
database size, because a demo cannot restore hundreds of gigabytes.
"""

from __future__ import annotations

import hashlib
import random
import sqlite3
from dataclasses import dataclass

from .estate import Environment

GB_PER_MINUTE = 6.0
SLOW_GB_PER_MINUTE = 1.5
SETUP_MINUTES = 12
TABLES = ("accounts", "records", "audit_log")


@dataclass
class Backup:
    blob: bytes
    manifest: dict
    age_hours: float


def _digest(db: sqlite3.Connection, table: str) -> tuple[int, str]:
    h, n = hashlib.sha256(), 0
    for row in db.execute(f"SELECT id, body FROM {table} ORDER BY id"):  # noqa: S608 - fixed table names
        h.update(repr(row).encode())
        n += 1
    return n, h.hexdigest()


def take_backup(env: Environment, day: str, faults: set[str]) -> Backup:
    rng = random.Random(f"{env.key}:{day}")
    db = sqlite3.connect(":memory:")
    for table in TABLES:
        db.execute(f"CREATE TABLE {table} (id INTEGER PRIMARY KEY, body TEXT)")
        db.executemany(f"INSERT INTO {table} VALUES (?, ?)",  # noqa: S608
                       [(i, f"{table}-{rng.getrandbits(64):016x}") for i in range(env.rows)])
    db.commit()
    manifest = {t: dict(zip(("rows", "sha256"), _digest(db, t), strict=True)) for t in TABLES}
    if "short_dump" in faults:
        db.execute("DELETE FROM audit_log WHERE id >= ?", (env.rows - env.rows // 8,))
        db.commit()
    blob = db.serialize()
    db.close()
    if "corrupt_file" in faults:
        blob = blob[: len(blob) // 2]
    limit = env.targets["rpo_hours"]
    age = limit * 2.5 if "stale_backup" in faults else round(rng.uniform(0.2, 0.7) * limit, 1)
    return Backup(blob, manifest, age)


def restore_test(env: Environment, backup: Backup, faults: set[str]) -> dict:
    targets = env.targets
    rate = SLOW_GB_PER_MINUTE if "slow_restore" in faults else GB_PER_MINUTE
    minutes = round(SETUP_MINUTES + env.size_gb / rate)
    problems: list[str] = []
    restored: dict = {}
    db = sqlite3.connect(":memory:")
    try:
        db.deserialize(backup.blob)
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise sqlite3.DatabaseError("integrity check failed")
        for table, expected in backup.manifest.items():
            rows, sha = _digest(db, table)
            restored[table] = {"rows": rows, "sha256": sha}
            if rows != expected["rows"]:
                problems.append(f"table {table} restored {rows} of {expected['rows']} rows")
            elif sha != expected["sha256"]:
                problems.append(f"table {table} content differs from the manifest")
    except sqlite3.DatabaseError as err:
        problems.append(f"backup file would not restore ({err})")
    finally:
        db.close()
    if backup.age_hours > targets["rpo_hours"]:
        problems.append(f"newest backup is {backup.age_hours:g} hours old, objective is {targets['rpo_hours']}")
    if minutes > targets["rto_minutes"]:
        problems.append(f"restore takes {minutes} minutes, objective is {targets['rto_minutes']}")
    return {
        "observed": {"backup_age_hours": backup.age_hours, "restore_minutes": minutes, "backup_sha256": hashlib.sha256(backup.blob).hexdigest(),
                     "restored_rows": {t: v["rows"] for t, v in restored.items()}},
        "required": {"rpo_hours": targets["rpo_hours"], "rto_minutes": targets["rto_minutes"],
                     "rows": {t: v["rows"] for t, v in backup.manifest.items()}},
        "problems": problems,
    }
