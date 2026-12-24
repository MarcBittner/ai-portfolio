"""Checks a specialty pharmacy dispense file with SQL before anyone builds on it."""
import csv
import io
import re
import sqlite3
from datetime import date

FILE_COLUMNS = ["dispense_id", "patient_key", "ndc", "ship_date", "units"]
STOCK_COLUMNS = ["ndc", "opening_units", "received_units"]
MAX_ROWS = 5000
SHOWN = 5

CHECKS = [
    ("rows", "Row count equals the control total", None, """
SELECT COUNT(*) AS rows_found, :control_rows AS control_total
FROM dispense
HAVING COUNT(*) <> :control_rows"""),
    ("units", "Units equal the control total", None, """
SELECT COALESCE(SUM(units), 0) AS units_found, :control_units AS control_total
FROM dispense
HAVING COALESCE(SUM(units), 0) <> :control_units"""),
    ("duplicates", "No dispense is sent twice", "dispense ID", """
SELECT dispense_id, COUNT(*) AS times_sent, MIN(line) AS first_line, MAX(line) AS last_line
FROM dispense
GROUP BY dispense_id
HAVING COUNT(*) > 1
ORDER BY first_line"""),
    ("patient", "Every dispense has a patient key", "row", """
SELECT line, dispense_id, ndc, units
FROM dispense
WHERE patient_key = ''
ORDER BY line"""),
    ("product", "Every NDC is a product in scope", "row", """
SELECT d.line, d.dispense_id, d.ndc
FROM dispense d
LEFT JOIN stock s ON s.ndc = d.ndc
WHERE s.ndc IS NULL
ORDER BY d.line"""),
    ("stock", "The pharmacy had the units it says it dispensed", "product", """
SELECT s.ndc, s.opening_units + s.received_units AS available, SUM(d.units) AS dispensed,
       SUM(d.units) - s.opening_units - s.received_units AS too_many
FROM stock s
JOIN dispense d ON d.ndc = s.ndc
GROUP BY s.ndc
HAVING SUM(d.units) > s.opening_units + s.received_units
ORDER BY s.ndc"""),
]


class FileError(ValueError):
    pass


def _read(text, columns, what):
    rows = [r for r in csv.reader(io.StringIO(text.strip().lstrip("\ufeff"))) if r]
    if not rows:
        raise FileError(f"The {what} is empty.")
    head = [c.strip().lower() for c in rows[0]]
    missing = [c for c in columns if c not in head]
    if missing:
        raise FileError(f"The {what} needs the column {', '.join(missing)} in its first line.")
    if len(rows) - 1 > MAX_ROWS:
        raise FileError(f"The {what} has {len(rows) - 1} rows. This page checks at most {MAX_ROWS}.")
    for n, r in enumerate(rows[1:], 2):
        if len(r) != len(head):
            raise FileError(f"The {what}, line {n}: {len(r)} values for {len(head)} columns.")
        yield n, {k: v.strip() for k, v in zip(head, r)}


def _whole(value, what, line, name):
    if not re.fullmatch(r"[0-9]{1,9}", value):
        raise FileError(f"The {what}, line {line}: {name} must be a whole number, not \"{value[:30]}\".")
    return int(value)


def check_file(text, stock_text, control_rows, control_units):
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE dispense (line INTEGER, dispense_id TEXT, patient_key TEXT, ndc TEXT, "
               "ship_date TEXT, units INTEGER)")
    db.execute("CREATE TABLE stock (ndc TEXT PRIMARY KEY, opening_units INTEGER, received_units INTEGER)")
    try:
        count = 0
        for line, r in _read(text, FILE_COLUMNS, "dispense file"):
            if not re.fullmatch(r"\d{4}-\d\d-\d\d", r["ship_date"]) or not _is_day(r["ship_date"]):
                raise FileError(f"The dispense file, line {line}: ship_date must look like 2027-03-08, "
                                f"not \"{r['ship_date'][:30]}\".")
            db.execute("INSERT INTO dispense VALUES (?,?,?,?,?,?)", (
                line, r["dispense_id"], r["patient_key"], r["ndc"], r["ship_date"],
                _whole(r["units"], "dispense file", line, "units")))
            count += 1
        for line, r in _read(stock_text, STOCK_COLUMNS, "stock table"):
            try:
                db.execute("INSERT INTO stock VALUES (?,?,?)", (
                    r["ndc"], _whole(r["opening_units"], "stock table", line, "opening_units"),
                    _whole(r["received_units"], "stock table", line, "received_units")))
            except sqlite3.IntegrityError:
                raise FileError(f"The stock table, line {line}: the NDC {r['ndc'][:30]} is listed twice.") from None
        checks = [_run(db, c, {"control_rows": control_rows, "control_units": control_units}) for c in CHECKS]
    except (FileError, csv.Error) as e:
        words = str(e) if isinstance(e, FileError) else "This is not readable as comma-separated text."
        return {"accepted": False, "error": words, "checks": [], "rows": 0}
    finally:
        db.close()
    return {"accepted": all(c["passed"] for c in checks), "error": None, "checks": checks, "rows": count}


def _is_day(value):
    try:
        return bool(date.fromisoformat(value))
    except ValueError:
        return False


def _run(db, check, totals):
    key, title, noun, sql = check
    rows = [dict(r) for r in db.execute(sql, {k: v for k, v in totals.items() if f":{k}" in sql})]
    out = {"id": key, "title": title, "sql": sql.strip(), "passed": not rows, "rows": rows[:SHOWN],
           "more": max(0, len(rows) - SHOWN)}
    if noun is None:
        value, want = (("COUNT(*)", "control_rows") if key == "rows" else ("COALESCE(SUM(units), 0)", "control_units"))
        found = db.execute(f"SELECT {value} FROM dispense").fetchone()[0]
        unit = "row" if key == "rows" else "unit"
        out["found"] = f"{found} {unit}{'' if found == 1 else 's'}"
        out["expected"] = str(totals[want])
        out["result"] = f"{found} in the file, {totals[want]} in the control total"
    else:
        out["result"] = f"{len(rows) or 'No'} {noun}{'' if len(rows) == 1 else 's'} affected"
    return out
