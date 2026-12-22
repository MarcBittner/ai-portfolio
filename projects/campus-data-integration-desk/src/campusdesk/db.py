import os
from datetime import date, timedelta
from pathlib import Path

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from . import extracts, rules

SCHEMA = Path(__file__).with_name("schema.sql").read_text()
ENGINEERS = [("Priya N.", 30), ("Marcus T.", 30), ("Lena O.", 36)]
PLAN = {"northfield": ("Priya N.", 12, 34), "harbor": ("Marcus T.", 9, 66), "ridgeline": ("Priya N.", 30, 20)}


def connect() -> psycopg.Connection:
    return psycopg.connect(os.environ["DATABASE_URL"], row_factory=dict_row)


def reset(today: date | None = None) -> None:
    today = today or date.today()
    with connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(1)")
        c.execute(SCHEMA)
        for engineer in ENGINEERS:
            c.execute("INSERT INTO desk.engineer VALUES (%s, %s)", engineer)
        for key, spec in extracts.CAMPUSES.items():
            engineer, days, hours = PLAN[key]
            c.execute("INSERT INTO desk.campus (key, name, module, sis, engineer, go_live, hours_left)"
                      " VALUES (%s,%s,%s,%s,%s,%s,%s)",
                      (key, spec["name"], spec["module"], spec["sis"], engineer, today + timedelta(days), hours))
            for field, column in spec["columns"].items():
                if field not in spec["unmapped"]:
                    c.execute("INSERT INTO desk.field_map VALUES (%s,%s,%s)", (key, field, column))
            for code, term in spec["crosswalk"].items():
                c.execute("INSERT INTO desk.term_map VALUES (%s,%s,%s)", (key, code, term))
    for key in ("harbor", "ridgeline"):
        run_load(key)


def mappings(c: psycopg.Connection, key: str) -> tuple[dict[str, str], dict[str, str]]:
    fields = c.execute("SELECT field, source_column FROM desk.field_map WHERE campus=%s", (key,)).fetchall()
    terms = c.execute("SELECT source_code, term FROM desk.term_map WHERE campus=%s", (key,)).fetchall()
    return ({r["field"]: r["source_column"] for r in fields}, {r["source_code"]: r["term"] for r in terms})


def _stage(c: psycopg.Connection, table: str, key: str, frame) -> None:
    columns = ", ".join(["campus", "line", *frame.columns])
    c.execute(f"DELETE FROM desk.{table} WHERE campus=%s", (key,))
    with c.cursor().copy(f"COPY desk.{table} ({columns}) FROM STDIN") as copy:
        for line, row in enumerate(frame.itertuples(index=False), start=2):
            copy.write_row((key, line, *row))


def run_load(key: str) -> None:
    with connect() as c:
        c.execute("SELECT 1 FROM desk.campus WHERE key=%s FOR UPDATE", (key,))
        fields, terms = mappings(c, key)
        students = rules.check_students(extracts.read(key, "students"), fields)
        accepted = set(students.loc[students["reason"] == "", "student_id"])
        enrollments = rules.check_enrollments(extracts.read(key, "enrollments"), fields, terms, accepted)
        _stage(c, "stage_student", key, students)
        _stage(c, "stage_enrollment", key, enrollments)
        rows = {r["dataset"]: r for r in c.execute("SELECT * FROM desk.publish(%s)", (key,)).fetchall()}
        hours = {"published": rows["enrollments"]["published_hours"], "rejected": rows["enrollments"]["rejected_hours"],
                 "control": extracts.control_totals(key)["credit_hours"]}
        result = {"datasets": rows, "checks": rules.gate(rows, fields, hours)}
        c.execute("UPDATE desk.campus SET result=%s, run_no=run_no+1, live=false WHERE key=%s", (Jsonb(result), key))
