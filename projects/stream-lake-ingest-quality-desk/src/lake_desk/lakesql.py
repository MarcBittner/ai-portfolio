from __future__ import annotations

import sqlite3
import time

CANNED = {
    "Events per day (partition pruning by day)": "SELECT day, COUNT(*) AS events, SUM(units) AS units FROM silver GROUP BY day ORDER BY day",
    "Top 5 accounts by units": "SELECT account, SUM(units) AS units, COUNT(*) AS events FROM silver GROUP BY account ORDER BY units DESC LIMIT 5",
    "Delivery rate per account (sent vs delivered)": (
        "SELECT account, SUM(kind='sms_sent') AS sent, SUM(kind='sms_delivered') AS delivered, "
        "ROUND(100.0*SUM(kind='sms_delivered')/NULLIF(SUM(kind='sms_sent'),0),1) AS pct FROM silver GROUP BY account ORDER BY sent DESC LIMIT 8"
    ),
    "Why events were quarantined": "SELECT reason, COUNT(*) AS n FROM quarantine GROUP BY reason ORDER BY n DESC",
}


def run_select(db: sqlite3.Connection, sql: str) -> dict:
    s = sql.strip().rstrip(";").strip()
    if ";" in s or s.split(None, 1)[0].upper() not in ("SELECT", "WITH"):
        raise ValueError("read-only console: one SELECT or WITH statement")
    deadline = time.monotonic() + 3
    db.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10000)
    db.execute("PRAGMA query_only=ON")
    try:
        cur = db.execute(s)
        rows = cur.fetchmany(200)
        return {"columns": [d[0] for d in cur.description], "rows": rows}
    except sqlite3.Error as e:
        raise ValueError(str(e)) from e
    finally:
        db.set_progress_handler(None, 0)
        db.execute("PRAGMA query_only=OFF")
