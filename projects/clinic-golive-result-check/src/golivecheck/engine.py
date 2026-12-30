"""Where each result lands with a given site setup."""

import sqlite3

from . import sample
from .hl7 import parse

# id, label, why it matters
FIXES = [
    ("alias", "Map the clinic's code KSER to Potassium", "The lab sends potassium under its own code, so the inbox does not know the test."),
    ("units", "Convert glucose from mmol/L to mg/dL", "This lab reports glucose in another unit than the inbox ranges use."),
    ("clinician", f"Add {sample.NEW_CLINICIAN[1]} to the directory", "A new clinician's results have nobody to go to."),
    ("ranges", "Judge by our ranges when the lab sends no flag", "A dangerous value with an empty flag is otherwise filed as routine."),
    ("duplicates", "Skip a message that was sent twice", "The same result otherwise appears twice and is reviewed twice."),
    ("corrections", "A corrected result replaces the first one", "The wrong value otherwise stays beside the right one."),
    ("unmatched", "Give unmatched patients to the front desk", "No setting can guess the patient. A named person has to."),
]
FIX_IDS = [f[0] for f in FIXES]

# The routing inputs come from one join, so the query shown on the page is the query that runs.
LOOKUP_SQL = """SELECT r.n, t.name, t.unit AS expected_unit, t.low, t.high, t.urgent_low, t.urgent_high,
       c.name AS clinician_name, p.mrn IS NOT NULL AS known_patient
FROM results r
LEFT JOIN code_map m   ON m.local_code = r.code
LEFT JOIN tests t      ON t.code = COALESCE(m.code, r.code)
LEFT JOIN clinicians c ON c.id = r.clinician
LEFT JOIN patients p   ON p.mrn = r.mrn
ORDER BY r.n"""


def _database(results: list[dict], fixes: set[str]) -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(
        "CREATE TABLE tests(code TEXT PRIMARY KEY, name TEXT, unit TEXT, low REAL, high REAL, urgent_low REAL, urgent_high REAL);"
        "CREATE TABLE code_map(local_code TEXT PRIMARY KEY, code TEXT);"
        "CREATE TABLE clinicians(id TEXT PRIMARY KEY, name TEXT);"
        "CREATE TABLE patients(mrn TEXT PRIMARY KEY);"
        "CREATE TABLE results(n INTEGER PRIMARY KEY, code TEXT, clinician TEXT, mrn TEXT);"
    )
    people = dict(sample.CLINICIANS)
    if "clinician" in fixes:
        people[sample.NEW_CLINICIAN[0]] = sample.NEW_CLINICIAN[1]
    db.executemany("INSERT INTO tests VALUES(?,?,?,?,?,?,?)", sample.TESTS)
    if "alias" in fixes:
        db.execute("INSERT INTO code_map VALUES(?,?)", sample.LOCAL_ALIAS)
    db.executemany("INSERT INTO clinicians VALUES(?,?)", people.items())
    db.executemany("INSERT INTO patients VALUES(?)", [(m,) for m in sorted(sample.PATIENTS)])
    db.executemany("INSERT INTO results VALUES(?,?,?,?)", [(n, r["code"], r["clinician"], r["mrn"]) for n, r in enumerate(results)])
    return db


def _route(r: dict, look: sqlite3.Row, fixes: set[str]) -> dict:
    name, value, unit = look["name"], r["value"], r["unit"]
    out = {
        "test": name or r["code"],
        "shown": f"{value:g} {unit}".strip(),
        "patient": r["mrn"],
        "clinician": look["clinician_name"] or r["clinician"] or "none",
        "control_id": r["control_id"],
    }

    def held(reason: str, owner: str) -> dict:
        return {**out, "queue": "held", "reason": reason, "owner": owner}

    if not look["known_patient"]:
        owner = "front desk" if "unmatched" in fixes else ""
        return held("No patient with this number", owner)
    if not name:
        return held(f"Test code {r['code']} is not known", "")
    if not look["clinician_name"]:
        return held("The ordering clinician is not in the directory", "")
    if unit != look["expected_unit"]:
        if not ("units" in fixes and name == "Glucose" and unit == "mmol/L"):
            return held(f"Unit {unit or '(none)'} instead of {look['expected_unit']}", "")
        value = round(value * sample.MMOL_TO_MGDL, 1)
        out["shown"] += f" = {value:g} mg/dL"
    flag = r["flag"]
    if flag in ("HH", "LL"):
        queue, reason = "urgent", f"Lab flag {flag}"
    elif flag in ("H", "L", "A"):
        queue, reason = "review", f"Lab flag {flag}"
    elif "ranges" not in fixes:
        queue, reason = "routine", "The lab sent no flag"
    elif value < look["urgent_low"] or value > look["urgent_high"]:
        queue, reason = "urgent", "Outside the urgent range"
    elif value < look["low"] or value > look["high"]:
        queue, reason = "review", "Outside the normal range"
    else:
        queue, reason = "routine", "Inside the normal range"
    return {**out, "queue": queue, "reason": reason, "owner": ""}


def route_all(messages: list[str], fixes: set[str]) -> list[dict]:
    results = [parse(m) for m in messages]
    db = _database(results, fixes)
    looks = db.execute(LOOKUP_SQL).fetchall()
    db.close()
    rows: list[dict] = []
    seen: set[str] = set()
    orders: dict[tuple, int] = {}
    for r, look in zip(results, looks, strict=True):
        row = _route(r, look, fixes)
        if r["control_id"] in seen and "duplicates" in fixes:
            row = {**row, "queue": "skipped", "reason": "Same message sent twice", "owner": ""}
        else:
            key = (r["mrn"], r["order_no"], r["code"])
            if r["status"] == "C" and key in orders and "corrections" in fixes:
                rows[orders[key]] = {**rows[orders[key]], "queue": "replaced", "reason": "The lab corrected it", "owner": ""}
            orders[key] = len(rows)
        seen.add(r["control_id"])
        rows.append(row)
    return rows


PROBLEMS = {"missed": "Urgent result not flagged", "held": "Stuck, nobody sees it", "twice": "Shown twice", "stale": "Old value still shown", "wrong": "Wrong queue"}


def _problem(row: dict, expected: str) -> str:
    got = row["queue"]
    if got == expected:
        return "" if got != "held" or row["owner"] else "held"
    if got == "held":
        return "held"
    if expected == "urgent":
        return "missed"
    if expected == "skipped":
        return "twice"
    if expected == "replaced":
        return "stale"
    return "wrong"


def replay(fixes: list[str]) -> dict:
    chosen = set(fixes)
    rows = route_all(sample.MESSAGES, chosen)
    for row, expected, raw in zip(rows, sample.EXPECTED, sample.MESSAGES, strict=True):
        row["problem"] = _problem(row, expected)
        row["message"] = raw
    counts = {k: sum(r["problem"] == k for r in rows) for k in ("missed", "held", "twice", "stale", "wrong")}
    open_items = [r for r in rows if r["queue"] == "held" and r["owner"]]
    ready = not any(r["problem"] for r in rows)
    return {
        "site": sample.SITE,
        "ready": ready,
        "total": len(rows),
        "correct": sum(not r["problem"] for r in rows),
        "counts": counts,
        "rows": rows,
        "sql": LOOKUP_SQL,
        "note": note(chosen, rows, open_items, ready),
    }


def note(fixes: set[str], rows: list[dict], open_items: list[dict], ready: bool) -> str:
    bad = [r for r in rows if r["problem"]]
    lines = [
        f"# Go-live note: {sample.SITE}",
        "",
        f"Decision: {'GO' if ready else 'NOT YET'}",
        f"Sample replayed: {len(rows)} result messages, {len(rows) - len(bad)} end where they should.",
        "",
        "## Setup applied",
        *([f"- {label}. {why}" for fid, label, why in FIXES if fid in fixes] or ["- none"]),
        "",
        "## Still wrong",
        *([f"- {r['control_id']} {r['test']} {r['shown']}: {PROBLEMS[r['problem']]}. In {r['queue']}: {r['reason']}." for r in bad] or ["- none"]),
        "",
        "## Open items with an owner",
        *([f"- {r['control_id']} patient {r['patient']}: {r['reason']}. Owner: {r['owner']}." for r in open_items] or ["- none"]),
        "",
        "## First day",
        "- Look at the held queue at 10:00 and 15:00.",
        "- Compare the lab's count of sent results with the count received.",
    ]
    return "\n".join(lines) + "\n"


def one(message: str, fixes: list[str]) -> dict:
    row = route_all([message], set(fixes))[0]
    return {k: row[k] for k in ("test", "shown", "patient", "clinician", "queue", "reason", "owner")}
