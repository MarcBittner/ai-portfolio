"""One check suite, written once, run on every program's model in SQLite. A change to a staging query is
run beside the current one and blocked when it makes any check or total worse."""

import re
import sqlite3
from datetime import date, timedelta

from . import data

ROWS_SHOWN = 6

# id, title, plain words, SQL that returns the rows that fail. {raw} {key} {fee} name the source table and columns.
CHECKS = [
    ("unique_id", "One row per application", "the same application is counted more than once",
     "SELECT app_id, COUNT(*) AS times FROM model GROUP BY app_id HAVING COUNT(*) > 1"),
    ("required", "Required fields are filled", "a required field is empty",
     ("SELECT app_id, person_id, submitted_on, status FROM model\n"
     "WHERE app_id IS NULL OR person_id IS NULL OR submitted_on IS NULL OR status IS NULL")),
    ("status", "Status is one we know", "a status nobody has defined, so reports cannot place it",
     "SELECT app_id, status FROM model\nWHERE status NOT IN ('received', 'in_review', 'approved', 'denied')"),
    ("date_order", "Decision is not before submission", "a decision is dated before the application arrived",
     "SELECT app_id, submitted_on, decided_on FROM model WHERE decided_on < submitted_on"),
    ("office", "Office exists in the office list", "an application points at an office that is not listed",
     "SELECT app_id, office_id FROM model\nWHERE office_id NOT IN (SELECT office_id FROM offices)"),
    ("fee", "Fee is zero or more", "a fee is negative",
     "SELECT app_id, fee FROM model WHERE fee < 0"),
    ("no_lost_rows", "Every source application reaches the model", "applications in the source are missing",
     "SELECT {key} AS app_id FROM {raw}\nWHERE {key} NOT IN (SELECT app_id FROM model WHERE app_id IS NOT NULL)"),
    ("fee_total", "Fee total matches the source", "the money total differs from the source",
     ("SELECT s.total AS source_total, m.total AS model_total\n"
     "FROM (SELECT COALESCE(SUM({fee}), 0) AS total FROM {raw}) AS s,\n"
     "     (SELECT COALESCE(SUM(fee), 0) AS total FROM model) AS m\nWHERE s.total <> m.total")),
    ("fresh", "New data arrived recently", "no new application has arrived within the allowed days",
     ("SELECT MAX(submitted_on) AS newest, '{limit}' AS must_be_on_or_after FROM model\n"
     "HAVING COALESCE(MAX(submitted_on), '') < '{limit}'")),
]

LINT = [
    (r"(?i)\bselect\s+\*", "SELECT * : a new source column would slip into the model unnoticed. Name the columns."),
    (r"(?i)\bdistinct\b", "DISTINCT can hide a duplicating join. Fix the join instead."),
    (r"(?i)(?<!left )\bjoin\b", "An inner join drops rows with no match. If that is meant, say so and count them."),
    (r"(?is)\bjoin\s+offices\b(?!.*is_current)",
     "The office table keeps history (more than one row per office) and the join does not pick the current row."),
]


def _connect(program: str, extra: list[list]) -> sqlite3.Connection:
    spec = data.PROGRAMS[program]
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE offices (office_id TEXT, office_name TEXT, region TEXT, is_current INTEGER)")
    db.executemany("INSERT INTO offices VALUES (?, ?, ?, ?)", data.OFFICES)
    db.execute(f"CREATE TABLE {spec['table']} ({', '.join(spec['columns'])})")
    db.executemany(f"INSERT INTO {spec['table']} VALUES (?, ?, ?, ?, ?, ?, ?)", data.raw_rows(program) + extra)
    return db


def _limit(max_age_days: int) -> str:
    return (data.LOAD_DATE - timedelta(days=max_age_days)).isoformat()


def check_sql(program: str, sql: str, max_age_days: int) -> str:
    cols = data.PROGRAMS[program]["columns"]
    return sql.format(raw=data.PROGRAMS[program]["table"], key=cols[0], fee=cols[6], limit=_limit(max_age_days))


def run_suite(program: str, staging: str, extra: list[list], max_age_days: int) -> dict:
    db = _connect(program, extra)
    try:
        db.execute(f"CREATE TABLE model AS {staging}")
        results = []
        for cid, title, plain, sql in CHECKS:
            cur = db.execute(check_sql(program, sql, max_age_days))
            names = [d[0] for d in cur.description]
            bad = cur.fetchall()
            results.append({"id": cid, "title": title, "plain": plain, "passed": not bad, "failing": len(bad),
                            "columns": names, "rows": [list(r) for r in bad[:ROWS_SHOWN]]})
        rows, fees = db.execute("SELECT COUNT(*), COALESCE(SUM(fee), 0) FROM model").fetchone()
    finally:
        db.close()
    return {"rows": rows, "fee_total": fees, "checks": results}


def program_of(program: object) -> str:
    if not isinstance(program, str) or program not in data.PROGRAMS:
        raise ValueError("program: must be one of " + ", ".join(data.PROGRAMS))
    return program


def age_of(program: str, value: object) -> int:
    if value is None:
        return data.PROGRAMS[program]["max_age_days"]
    if type(value) is not int or not 1 <= value <= 365:
        raise ValueError("max_age_days: must be a whole number from 1 to 365")
    return value


def record_of(program: str, value: object) -> list[list]:
    """A record the visitor adds, in the model's field names. It goes into the source table for this run only."""
    if value is None:
        return []
    if not isinstance(value, dict):
        raise ValueError("record: must be an object")  # noqa: TRY004
    out = []
    for field in data.MODEL[:-1]:
        v = value.get(field, "")
        if not isinstance(v, str) or len(v) > 40:
            raise ValueError(f"record.{field}: must be text of at most 40 characters")
        v = v.strip()
        if v and field.endswith("_on"):
            try:
                v = date.fromisoformat(v).isoformat()
            except ValueError:
                raise ValueError(f"record.{field}: must be a date like 2026-12-30") from None
        out.append(v or None)
    fee = value.get("fee", 0)
    if type(fee) not in (int, float) or not -1_000_000 <= fee <= 1_000_000:
        raise ValueError("record.fee: must be a number between -1000000 and 1000000")
    return [[*out, fee]]


def overview(extra_program: str | None = None, extra: list[list] | None = None, ages: dict | None = None) -> list[dict]:
    out = []
    for key, spec in data.PROGRAMS.items():
        age = (ages or {}).get(key, spec["max_age_days"])
        res = run_suite(key, data.BASE_SQL[key], extra if key == extra_program and extra else [], age)
        failed = [c for c in res["checks"] if not c["passed"]]
        if failed:
            summary = "Do not report from this data yet: " + "; ".join(c["plain"] for c in failed) + "."
        else:
            summary = "Safe to report from: every check passes."
        out.append({"program": key, "name": spec["name"], "max_age_days": age, "failed": len(failed),
                    "summary": summary, **res})
    return out


def lint(sql: str) -> list[str]:
    return [note for pattern, note in LINT if re.search(pattern, sql)]


def review(program: str, change: str) -> dict:
    if not isinstance(change, str) or change not in data.CHANGES:
        raise ValueError("change: must be one of " + ", ".join(data.CHANGES))
    age = data.PROGRAMS[program]["max_age_days"]
    new_sql = data.change_sql(program, change)
    before = run_suite(program, data.BASE_SQL[program], [], age)
    after = run_suite(program, new_sql, [], age)
    worse, old = [], []
    for b, a in zip(before["checks"], after["checks"], strict=True):
        if a["passed"]:
            continue
        if b["passed"] or a["failing"] > b["failing"]:
            worse.append(a)
        else:
            old.append(a["title"])
    reasons = [f"{c['title']}: {c['failing']} failing after the change, "
               f"{next(x['failing'] for x in before['checks'] if x['id'] == c['id'])} before." for c in worse]
    for label, field in (("Model rows", "rows"), ("Fee total", "fee_total")):
        if before[field] != after[field]:
            reasons.append(f"{label}: {before[field]} before, {after[field]} after.")
    return {"program": program, "change": change, "title": data.CHANGES[change]["title"],
            "says": data.CHANGES[change]["says"], "current_sql": data.BASE_SQL[program], "new_sql": new_sql,
            "blocked": bool(reasons), "reasons": reasons, "already_failing": old, "notes": lint(new_sql),
            "before": {k: before[k] for k in ("rows", "fee_total")},
            "after": {k: after[k] for k in ("rows", "fee_total")}, "evidence": worse}


def approve(program: str, change: str, reviewer: object) -> dict:
    if not isinstance(reviewer, str) or not 2 <= len(reviewer.strip()) <= 60:
        raise ValueError("reviewer: type your name (2 to 60 characters)")
    found = review(program, change)
    if found["blocked"]:
        raise ValueError("change: blocked, it cannot be approved. " + " ".join(found["reasons"]))
    record = [f"Approved by {reviewer.strip()} for {data.PROGRAMS[program]['name']}: {found['title']}.",
              f"Model rows {found['after']['rows']}, fee total {found['after']['fee_total']}, unchanged by the change."]
    if found["already_failing"]:
        record.append("Still failing before and after: " + ", ".join(found["already_failing"]) + ".")
    return {"record": "\n".join(record)}
