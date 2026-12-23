"""The SQL behind the payment edits, the model features and the saved queries, plus the read-only query box."""

from __future__ import annotations

import sqlite3
import time

EDITS = {
    "dup": ("Same member, provider, service and date", """
SELECT later.claim_id FROM claims later
WHERE EXISTS (SELECT 1 FROM claims first
              WHERE first.member_id = later.member_id AND first.provider_id = later.provider_id
                AND first.proc_code = later.proc_code AND first.service_date = later.service_date
                AND first.claim_id < later.claim_id)"""),
    "bundle": ("Part billed beside the service that includes it", """
SELECT part.claim_id FROM claims part
JOIN claims whole ON whole.member_id = part.member_id AND whole.provider_id = part.provider_id
                 AND whole.service_date = part.service_date
WHERE (part.proc_code = 'LAB-GLU' AND whole.proc_code = 'LAB-PANEL')
   OR (part.proc_code = 'IMG-CTNC' AND whole.proc_code = 'IMG-CT')"""),
    "units": ("More units than the service allows", """
SELECT c.claim_id FROM claims c JOIN codes k USING (proc_code) WHERE c.units > k.max_units"""),
    "rate": ("Paid above units times contract rate", """
SELECT claim_id FROM claims WHERE paid > units * contract_rate + 0.01"""),
}

SAVED = {
    "Providers who bill level 5 visits far more than their peers": """
SELECT provider_id,
       SUM(proc_code = 'OV-5') AS level_5,
       COUNT(*) AS office_visits,
       ROUND(100.0 * SUM(proc_code = 'OV-5') / COUNT(*), 1) AS level_5_percent
FROM claims
WHERE proc_code IN ('OV-3', 'OV-5')
GROUP BY provider_id
HAVING COUNT(*) >= 50
ORDER BY level_5_percent DESC
LIMIT 15""",
    "Overpaid dollars by error type, months already audited": """
SELECT a.error_type, COUNT(*) AS claims, ROUND(SUM(a.overpaid)) AS overpaid_dollars
FROM audit a
GROUP BY a.error_type
ORDER BY overpaid_dollars DESC""",
    "What each recovery firm found and what it cost": """
SELECT a.recovered_by, COUNT(*) AS claims, ROUND(SUM(a.overpaid)) AS recovered, ROUND(SUM(a.fee)) AS fees_paid
FROM audit a
WHERE a.recovered_by IS NOT NULL
GROUP BY a.recovered_by""",
    **{f"Payment edit: {name.lower()}": q.strip() + "\nLIMIT 50" for name, q in EDITS.values()},
}

ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION}


class QueryError(ValueError):
    pass


def run_readonly(path: str, query: str, limit: int = 100, seconds: float = 3.0) -> dict:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in ALLOWED else sqlite3.SQLITE_DENY)
        con.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 100_000)
        deadline = time.monotonic() + seconds
        con.set_progress_handler(lambda: time.monotonic() > deadline, 10_000)
        cur = con.execute(query)
        if cur.description is None:
            raise QueryError("Only SELECT queries run here.")
        rows = cur.fetchmany(limit + 1)
        return {"columns": [d[0] for d in cur.description], "rows": [list(r) for r in rows[:limit]], "more": len(rows) > limit}
    except (sqlite3.Error, sqlite3.Warning) as e:
        message = str(e)
        if "interrupted" in message:
            message = "The query ran too long and was stopped."
        elif "not authorized" in message:
            message = "Only SELECT queries run here."
        raise QueryError(message) from e
    finally:
        con.close()
