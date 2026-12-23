"""Run one nightly load in an in-memory warehouse: seed, inject a fault, check, size the damage, optionally fix."""
from functools import lru_cache
from importlib.resources import files

import duckdb

LAST_DAY = 20

METRICS = {
    "daily_attendance": {
        "label": "Average daily attendance", "unit": "%",
        "definition": "Present student-days divided by enrolled students times school days. Tardy counts as present.",
        "reports": ["Network dashboard", "Principal weekly report", "State attendance submission"],
        "state_reported": True,
    },
    "chronic_absence": {
        "label": "Chronically absent students", "unit": "",
        "definition": "Students not present on 10% or more of school days so far.",
        "reports": ["Network dashboard", "Family outreach call list", "Regional board pack"],
        "state_reported": True,
    },
    "present_latest_day": {
        "label": "Students present, latest day", "unit": "",
        "definition": "Students with a present or tardy code on the latest school day.",
        "reports": ["Network dashboard", "Meals and transport headcount"],
        "state_reported": False,
    },
}

CHECKS = {
    "one_row_per_student_day": "One attendance row per student per day",
    "known_attendance_code": "Every attendance code is one we know",
    "every_student_reported": "Every enrolled student has a row every school day",
}

INCIDENTS = {
    "new_code": {
        "label": "A student system upgrade renamed an attendance code",
        "check": "known_attendance_code",
        "layer": "Transform (landing to staging)",
        "cause": "The files arrived complete, but carry the code TDY, which the code table does not know. "
                 "The transform counts an unknown code as not present, so tardy students were counted absent.",
        "fix": "Map TDY to tardy in the code table and re-run the transform.",
    },
    "resend": {
        "label": "One region's files were delivered twice",
        "check": "one_row_per_student_day",
        "layer": "Source delivery (landing)",
        "cause": "A retried extract job loaded the same Delta rows again. The duplicates are already in the "
                 "landing table, so every count built on them is inflated.",
        "fix": "Keep the newest row per student and day, then re-run the transform.",
    },
    "missing_file": {
        "label": "Two schools sent no file",
        "check": "every_student_reported",
        "layer": "Source delivery (landing)",
        "cause": "No rows arrived from two Lakes schools for the last three school days. Missing rows read "
                 "as students who were not there.",
        "fix": "Load the files the schools re-send, then re-run the transform.",
    },
    "none": {"label": "Nothing went wrong", "check": None, "layer": None, "cause": None, "fix": None},
}


def sql(name):
    return files("schooldata").joinpath("sql", f"{name}.sql").read_text()


def rows(db, query):
    cur = db.execute(query)
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def warehouse():
    db = duckdb.connect(config={"threads": 1, "memory_limit": "160MB"})
    for step in ("seed", "transform", "semantic"):
        db.execute(sql(step))
    return db


def metric_values(db, as_of_day):
    return {k: db.execute(f"SELECT value FROM metric_{k}(?)", [as_of_day]).fetchone()[0] for k in METRICS}


def chronic(db):
    return {r[0] for r in db.execute("SELECT student_id FROM chronic_students(?)", [LAST_DAY]).fetchall()}


def run_checks(db):
    out = []
    for key, label in CHECKS.items():
        query = sql(f"check_{key}")
        failing = db.execute(f"SELECT count(*) FROM ({query})").fetchone()[0]
        out.append({"key": key, "label": label, "failing_rows": failing, "passed": failing == 0, "sql": query})
    return out


def impact(db, incident, would_publish):
    meta = INCIDENTS[incident]
    query = sql(f"check_{meta['check']}")
    total, students, schools, days, first, last = db.execute(
        f"SELECT count(*), count(DISTINCT student_id), count(DISTINCT school_id), count(DISTINCT school_date), "
        f"min(school_date), max(school_date) FROM ({query})").fetchone()
    names = rows(db, f"SELECT name, region, count(*) AS bad_rows FROM ({query}) q JOIN school USING (school_id) "
                     "GROUP BY school_id, name, region ORDER BY school_id")
    sample = rows(db, f"SELECT * FROM ({query}) LIMIT 5")
    wrong_list = chronic(db)

    db.execute(sql(f"fix_{incident}"))
    true_values = metric_values(db, LAST_DAY)
    true_list = chronic(db)
    moved = [k for k in METRICS if would_publish[k] != true_values[k]]
    severity = "SEV-1" if any(METRICS[k]["state_reported"] for k in moved) else "SEV-2"
    return {
        "rows": total, "students": students, "schools": names, "school_count": schools, "days": days,
        "first_date": str(first), "last_date": str(last), "sample": sample,
        "wrongly_on_call_list": len(wrong_list - true_list), "missed_from_call_list": len(true_list - wrong_list),
        "moved_metrics": moved, "reports": sorted({r for k in moved for r in METRICS[k]["reports"]}),
        "severity": severity, "true_values": true_values,
    }


def ticket(meta, check_label, size):
    return "\n".join([
        f"[{size['severity']}] {meta['label']}",
        f"Failed check: {check_label}",
        f"Where: {meta['layer']}",
        (f"Size: {size['rows']} rows, {size['students']} students, {size['school_count']} schools, "
         f"{size['days']} school days ({size['first_date']} to {size['last_date']})"),
        f"Reports held: {', '.join(size['reports'])}",
        f"Cause: {meta['cause']}",
        f"Fix: {meta['fix']}",
        "Done when: all three load checks pass and the held figures are republished.",
    ])


@lru_cache(maxsize=8)
def run(incident="new_code", fixed=False):
    meta = INCIDENTS[incident]
    db = warehouse()
    try:
        held = metric_values(db, LAST_DAY - 1)
        if meta["check"]:
            db.execute(sql(f"inject_{incident}"))
        would_publish = metric_values(db, LAST_DAY)
        found = size = None
        if meta["check"]:
            found = run_checks(db)
            size = impact(db, incident, would_publish)  # leaves the warehouse fixed
            if not fixed:
                db.close()
                db = warehouse()
                db.execute(sql(f"inject_{incident}"))
        checks = run_checks(db)
        ok = all(c["passed"] for c in checks)
        published = metric_values(db, LAST_DAY) if ok else held
        metrics = [{"key": k, **METRICS[k], "published": published[k], "held": not ok,
                    "unchecked": would_publish[k], "corrected": size["true_values"][k] if size else would_publish[k]}
                   for k in METRICS]
        alert = None
        if size:
            failed = next(c for c in found if c["key"] == meta["check"])
            alert = {**{k: meta[k] for k in ("label", "layer", "cause", "fix", "check")}, **size,
                     "resolved": ok, "ticket": ticket(meta, failed["label"], size)}
        return {"incident": incident, "fixed": fixed and bool(meta["check"]), "published_ok": ok,
                "metrics": metrics, "checks": checks, "alert": alert}
    finally:
        db.close()
