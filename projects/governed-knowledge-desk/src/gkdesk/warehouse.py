from __future__ import annotations

import re
import sqlite3
from typing import Any

from .data import ISSUED, MONTHS, REVOKED

METRICS = {
    "certificates_issued": {"definition": "sum of issued over v_certificates_monthly; test accounts are excluded in the view",
                            "view": "v_certificates_monthly", "owner": "Data and Business Insights"},
    "certificates_revoked": {"definition": "sum of revoked over v_certificates_monthly", "view": "v_certificates_monthly",
                             "owner": "Data and Business Insights"},
}
URI = "file:gkdesk?mode=memory&cache=shared"
_keep: sqlite3.Connection | None = None


def _build() -> None:
    global _keep
    if _keep is not None:
        return
    _keep = sqlite3.connect(URI, uri=True, check_same_thread=False)
    _keep.executescript("""
      CREATE TABLE raw_certificates (month TEXT, account_email TEXT, is_test INTEGER, issued INTEGER, revoked INTEGER);
      CREATE VIEW v_certificates_monthly AS
        SELECT month, SUM(issued) AS issued, SUM(revoked) AS revoked FROM raw_certificates WHERE is_test = 0 GROUP BY month;
    """)
    for m, i, r in zip(MONTHS, ISSUED, REVOKED, strict=True):
        _keep.execute("INSERT INTO raw_certificates VALUES (?,?,?,?,?)", (m, "buyer@example.invalid", 0, i, r))
        _keep.execute("INSERT INTO raw_certificates VALUES (?,?,?,?,?)", (m, "qa@example.invalid", 1, 9000, 0))
    _keep.commit()


def readonly() -> sqlite3.Connection:
    _build()
    c = sqlite3.connect(URI, uri=True, check_same_thread=False)
    c.execute("PRAGMA query_only = ON")
    return c


class Refused(Exception):
    pass


def check_sql(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise Refused("one statement only")
    if not re.match(r"(?is)^select\b", s):
        raise Refused("only SELECT is allowed; the connection is also read-only at the database")
    for name in re.findall(r"(?is)\b(?:from|join)\s+([a-z0-9_\.\"]+)", s):
        if not name.lower().startswith("v_"):
            raise Refused(f"{name} is not a curated view; agents read v_* views only")
    return s


def run(sql: str) -> dict[str, Any]:
    s = check_sql(sql)
    con = readonly()
    try:
        cur = con.execute(s)
        cols = [d[0] for d in cur.description]
        return {"columns": cols, "rows": [list(r) for r in cur.fetchmany(50)]}
    except sqlite3.Error as e:
        raise Refused(str(e)) from e
    finally:
        con.close()


def metric_sql(question: str) -> tuple[str, str] | None:
    q = question.lower()
    m = re.search(r"(20\d\d)[- ](\d\d)", q)
    names = {"july": "07", "august": "08", "september": "09", "october": "10", "november": "11"}
    month = None
    if m:
        month = f"{m.group(1)}-{m.group(2)}"
    else:
        for n, mm in names.items():
            if n in q:
                month = f"2026-{mm}"
    col = "revoked" if "revok" in q else "issued" if "issued" in q or "issue" in q else None
    if not col or not month:
        return None
    metric = "certificates_" + col
    return metric, f"SELECT month, {col} FROM v_certificates_monthly WHERE month = '{month}'"
