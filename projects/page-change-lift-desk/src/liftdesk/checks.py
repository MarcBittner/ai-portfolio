"""Data quality, in SQL an analyst can run on the same table elsewhere."""
from __future__ import annotations

import sqlite3

MISSING_SQL = """SELECT page, :weeks - COUNT(clicks) AS missing_weeks
FROM page_week
GROUP BY page
HAVING COUNT(clicks) < :weeks
ORDER BY missing_weeks DESC, page"""

THIN_SQL = """SELECT page, AVG(clicks) AS clicks_per_week
FROM page_week
GROUP BY page
HAVING AVG(clicks) < :floor
ORDER BY page"""


def data_checks(series: dict[str, list], floor: float) -> dict:
    weeks = max(len(v) for v in series.values())
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE page_week (page TEXT, week INTEGER, clicks INTEGER)")
    db.executemany("INSERT INTO page_week VALUES (?,?,?)", ((p, w, c) for p, v in series.items() for w, c in enumerate(v)))
    missing = db.execute(MISSING_SQL, {"weeks": weeks}).fetchall()
    thin = db.execute(THIN_SQL, {"floor": floor}).fetchall()
    db.close()
    return {
        "pages": len(series),
        "weeks": weeks,
        "pages_with_gaps": len(missing),
        "missing_page_weeks": sum(n for _, n in missing),
        "thin_pages": len(thin),
        "sql": [MISSING_SQL, THIN_SQL],
    }
