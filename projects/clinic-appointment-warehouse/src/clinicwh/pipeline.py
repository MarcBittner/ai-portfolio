"""Land four exports as text, then run the SQL files: stage, quality, star schema."""
import csv
import hashlib
import hmac
import io
import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path

import duckdb

from . import synth

SQL = Path(__file__).parent / "sql"
FIELDS = ["patient_id", "birth_date", "appt_at", "booked_at", "status", "reminder_arm", "provider"]
STATUS_CODES = {"ARR": "attended", "COMPLETED": "attended", "FULFILLED": "attended", "KEPT": "attended",
                "NS": "no_show", "NO SHOW": "no_show", "NOSHOW": "no_show", "MISSED": "no_show",
                "CXL": "cancelled", "CANCELLED": "cancelled", "CANX": "cancelled",
                "SCH": "booked", "SCHEDULED": "booked", "BOOKED": "booked", "PENDING": "booked"}
ARM_CODES = {"1W": "one_way", "A": "one_way", "NOTICE": "one_way", "PLAIN": "one_way",
             "2W": "two_way", "B": "two_way", "INTERACTIVE": "two_way", "REPLY": "two_way"}
KNOWN = {
    "north": {"patient_id": "PatientMRN", "birth_date": "DOB", "appt_at": "ApptDateTime", "booked_at": "BookedOn",
              "status": "Status", "reminder_arm": "ReminderType", "provider": "Provider"},
    "lakeside": {"patient_id": "pt_id", "birth_date": "birth_date", "appt_at": "visit_start",
                 "booked_at": "created_at", "status": "outcome", "reminder_arm": "sms_variant", "provider": "clinician"},
    "valley": {"patient_id": "patient_id", "birth_date": "birthDate", "appt_at": "start", "booked_at": "created",
               "status": "status", "reminder_arm": "reminder", "provider": "practitioner"},
}
KEY_SECRET = os.environ.get("PATIENT_KEY_SECRET", "invented-demo-data-only").encode()
SOURCES = [
    ("north", "north_appointments.csv", "CSV export"),
    ("lakeside", "lakeside_visits.psv", "Pipe-delimited extract"),
    ("valley", "valley_schedule.jsonl", "JSON lines from an API"),
    ("harbor", "harbor_dump.csv", "Newly acquired clinic, unmapped"),
]


def patient_key(source: str, patient_id: str) -> str:
    return hmac.new(KEY_SECRET, f"{source}:{patient_id}".encode(), hashlib.sha256).hexdigest()[:16]


def records(source: str, late: bool = False) -> list[tuple[int, dict]]:
    """(file sequence, row) pairs exactly as each system sent them."""
    if source == "valley":
        return [(1, json.loads(line)) for line in synth.valley().splitlines()]
    text = {"north": synth.north, "lakeside": synth.lakeside, "harbor": synth.harbor}[source]()
    delimiter = "|" if source == "lakeside" else ","
    out = [(1, r) for r in csv.DictReader(io.StringIO(text), delimiter=delimiter)]
    if source == "north" and late:
        out += [(2, r) for r in csv.DictReader(io.StringIO(synth.north_late()))]
    return out


def build(late: bool = False, mapping: dict[str, str] | None = None) -> duckdb.DuckDBPyConnection:
    mappings = dict(KNOWN, **({"harbor": mapping} if mapping else {}))
    con = duckdb.connect(config={"threads": 1, "memory_limit": "96MB"})
    con.create_function("patient_key", patient_key, ["VARCHAR", "VARCHAR"], "VARCHAR")
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["source", "file_seq", "row_no", *FIELDS])
    for source, columns in mappings.items():
        for n, (seq, row) in enumerate(records(source, late), 1):
            w.writerow([source, seq, n, *[row.get(columns.get(f, ""), "") for f in FIELDS]])
    with tempfile.NamedTemporaryFile("w", suffix=".csv") as f:
        f.write(buf.getvalue())
        f.flush()
        con.execute("CREATE TABLE landed AS SELECT * FROM read_csv(?, header=true, all_varchar=true)", [f.name])
    for table, codes in (("status_codes", STATUS_CODES), ("arm_codes", ARM_CODES)):
        con.execute(f"CREATE TABLE {table} (word VARCHAR, code VARCHAR)")
        con.executemany(f"INSERT INTO {table} VALUES (?, ?)", list(codes.items()))
    for script in sorted(SQL.glob("*.sql")):
        con.execute(script.read_text())
    return con


def rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    cur = con.execute(sql)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


RECONCILE = """
SELECT source,
  count(*) AS received,
  count(*) FILTER (WHERE problem IS NOT NULL) AS quarantined,
  (SELECT count(*) FROM ranked r WHERE r.source = c.source AND version > 1) AS superseded,
  (SELECT count(*) FROM fact_appointment f WHERE f.source = c.source) AS loaded
FROM checked c GROUP BY source ORDER BY source
"""
QUARANTINE = """
SELECT source, problem, count(*) AS rows, min(row_no) AS example_row
FROM checked WHERE problem IS NOT NULL GROUP BY ALL ORDER BY rows DESC, source
"""
REPORTS = {
    "no_show_by_clinic": ("No-show rate by clinic", """
SELECT source AS clinic,
  count(*) FILTER (WHERE status IN ('attended', 'no_show')) AS completed_slots,
  count(*) FILTER (WHERE status = 'no_show') AS no_shows,
  round(100.0 * count(*) FILTER (WHERE status = 'no_show')
        / nullif(count(*) FILTER (WHERE status IN ('attended', 'no_show')), 0), 1) AS no_show_pct
FROM fact_appointment
GROUP BY source ORDER BY no_show_pct DESC"""),
    "lead_time": ("No-show rate by booking lead time", """
SELECT CASE WHEN lead_days <= 7 THEN '1: up to 7 days' WHEN lead_days <= 21 THEN '2: 8 to 21 days'
            ELSE '3: over 21 days' END AS booked_ahead,
  count(*) AS slots,
  round(100.0 * avg(CASE WHEN status = 'no_show' THEN 1 ELSE 0 END), 1) AS no_show_pct
FROM fact_appointment
WHERE status IN ('attended', 'no_show')
GROUP BY booked_ahead ORDER BY booked_ahead"""),
    "monthly": ("Monthly trend with a 3-month rolling rate", """
WITH m AS (
  SELECT date_trunc('month', appt_at) AS month,
    count(*) FILTER (WHERE status = 'no_show') AS missed, count(*) AS slots
  FROM fact_appointment WHERE status IN ('attended', 'no_show') GROUP BY 1)
SELECT strftime(month, '%Y-%m') AS month, slots, missed,
  round(100.0 * sum(missed) OVER w / sum(slots) OVER w, 1) AS rolling_3m_no_show_pct
FROM m WINDOW w AS (ORDER BY month ROWS BETWEEN 2 PRECEDING AND CURRENT ROW)
ORDER BY month"""),
}


@lru_cache(maxsize=4)
def _summary(late: bool, mapping: tuple) -> str:
    con = build(late, dict(mapping) or None)
    try:
        return json.dumps({
            "reconciliation": rows(con, RECONCILE),
            "quarantine": rows(con, QUARANTINE),
            "tables": rows(con, "SELECT (SELECT count(*) FROM dim_patient) AS dim_patient, "
                                "(SELECT count(*) FROM dim_provider) AS dim_provider, "
                                "(SELECT count(*) FROM fact_appointment) AS fact_appointment"),
            "no_shows": con.execute("SELECT count(*) FROM fact_appointment WHERE status = 'no_show'").fetchone()[0],
        })
    finally:
        con.close()


def summary(late: bool = False, mapping: dict[str, str] | None = None) -> dict:
    return json.loads(_summary(late, tuple(sorted((mapping or {}).items()))))


def report(name: str, late: bool = False, mapping: dict[str, str] | None = None) -> dict:
    title, sql = REPORTS[name]
    con = build(late, mapping)
    try:
        return {"title": title, "sql": sql.strip(), "rows": rows(con, sql)}
    finally:
        con.close()
