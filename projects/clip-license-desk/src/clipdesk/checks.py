"""Data checks as SQL, so a data engineer can read and move each rule."""

from __future__ import annotations

import sqlite3

from .data import FIELDS

REPAIR = "UPDATE clips SET category = lower(trim(category)) WHERE category <> lower(trim(category))"

# Run in this order; each drops what it finds before the next one looks.
DROPS = [
    ("Same clip listed twice", "rowid NOT IN (SELECT min(rowid) FROM clips GROUP BY clip_id)"),
    ("No view count", "views IS NULL"),
    ("Impossible length", "seconds <= 0"),
    ("Views out of all proportion to shares (unit error)", "views > 20000 * (early_shares + 1)"),
]


def clean(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute(f"CREATE TABLE clips ({', '.join(FIELDS)})")
    db.executemany(f"INSERT INTO clips VALUES ({', '.join(':' + f for f in FIELDS)})", rows)
    report = [{"rule": "Category spelled several ways", "action": "repaired", "rows": db.execute(REPAIR).rowcount, "sql": REPAIR}]
    for rule, where in DROPS:
        sql = f"DELETE FROM clips WHERE {where}"
        report.append({"rule": rule, "action": "set aside", "rows": db.execute(sql).rowcount, "sql": sql})
    kept = [dict(r) for r in db.execute("SELECT * FROM clips ORDER BY day, clip_id")]
    db.close()
    return kept, report
