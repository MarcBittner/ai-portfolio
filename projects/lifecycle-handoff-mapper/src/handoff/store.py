"""The workflow inventory in SQLite, so the ranking is a query a People team can read."""

import sqlite3

from . import rules
from .data import SENSITIVE, WORKFLOWS

RANKING_SQL = """SELECT workflow,
  ROUND(SUM(CASE verdict WHEN 'agent' THEN minutes WHEN 'draft' THEN minutes * 0.7 ELSE 0 END) * runs / 60.0, 1) AS hours_back_per_month,
  ROUND(100.0 * SUM(verdict != 'person') / COUNT(*)) AS feasible_pct,
  ROUND(100.0 * SUM(source = 'api') / COUNT(*)) AS data_ready_pct,
  ROUND(100.0 * SUM(sensitive) / COUNT(*)) AS sensitive_pct
FROM steps GROUP BY workflow"""


def ranking() -> list[dict]:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE steps (workflow TEXT, step TEXT, runs INT, minutes INT, verdict TEXT, source TEXT, sensitive INT)")
    for key, w in WORKFLOWS.items():
        for s in w["steps"]:
            db.execute("INSERT INTO steps VALUES (?,?,?,?,?,?,?)", (key, s["id"], w["runs_per_month"], s["minutes"], rules.classify(s)[0], s["source"],
                                                                     int(bool(SENSITIVE & set(s["reads"] + s["writes"])))))
    rows = [dict(r) for r in db.execute(RANKING_SQL)]
    db.close()
    for r in rows:
        r["title"] = WORKFLOWS[r["workflow"]]["title"]
        r["score"] = round(r["hours_back_per_month"] * (r["feasible_pct"] / 100) * (r["data_ready_pct"] / 100) * (1 - r["sensitive_pct"] / 200), 1)
    return sorted(rows, key=lambda r: -r["score"])
