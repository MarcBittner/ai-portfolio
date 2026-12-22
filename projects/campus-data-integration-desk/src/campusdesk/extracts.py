"""Invented SIS extracts. Each campus has its own column names, term codes and planted source errors."""

import io
import random
from functools import lru_cache

import pandas as pd

TARGET_FIELDS = {
    "students": ["student_id", "first_name", "last_name", "email", "gpa"],
    "enrollments": ["student_id", "course_code", "term", "credit_hours"],
}
TERMS = ["2026SP", "2026FA"]

CAMPUSES = {
    "northfield": {
        "name": "Northfield State University", "module": "Student Success", "sis": "Banner", "students": 420,
        "columns": {"student_id": "SPRIDEN_ID", "first_name": "FIRST_NAME", "last_name": "LAST_NAME",
                    "email": "EMAIL_ADDR", "gpa": "CUM_GPA_4PT", "course_code": "CRSE", "term": "TERM_CODE",
                    "credit_hours": "CREDIT_HR"},
        "unmapped": ["gpa"], "terms": {"2026SP": "202610", "2026FA": "202680"}, "crosswalk": {"202610": "2026SP"},
        "bad": {"missing_id": 3, "duplicate_id": 2, "bad_email": 2, "orphan": 6},
    },
    "harbor": {
        "name": "Harbor Community College", "module": "Student Success", "sis": "Colleague", "students": 260,
        "columns": {"student_id": "PERSON.ID", "first_name": "FIRST", "last_name": "LAST", "email": "EMAIL",
                    "gpa": "GPA", "course_code": "COURSE", "term": "TERM", "credit_hours": "CREDITS"},
        "unmapped": [], "terms": {"2026SP": "26/SP", "2026FA": "26/FA"},
        "crosswalk": {"26/SP": "2026SP", "26/FA": "2026FA"},
        "bad": {"missing_id": 14, "duplicate_id": 6, "bad_email": 9, "orphan": 22},
    },
    "ridgeline": {
        "name": "Ridgeline College", "module": "Enrollment CRM", "sis": "PeopleSoft", "students": 310,
        "columns": {"student_id": "EMPLID", "first_name": "FNAME", "last_name": "LNAME", "email": "EMAIL_ADDR",
                    "gpa": "CUR_GPA", "course_code": "CATALOG_NBR", "term": "STRM", "credit_hours": "UNT_TAKEN"},
        "unmapped": [], "terms": {"2026SP": "2262", "2026FA": "2268"},
        "crosswalk": {"2262": "2026SP", "2268": "2026FA"},
        "bad": {"missing_id": 1, "duplicate_id": 1, "bad_email": 1, "orphan": 2},
    },
}

FIRST = ["Ada", "Ben", "Cleo", "Dev", "Ema", "Femi", "Gus", "Hana", "Ivo", "June", "Kofi", "Lina", "Mateo", "Noor"]
LAST = ["Abbott", "Banerjee", "Cruz", "Diaz", "Ellis", "Fofana", "Grant", "Huang", "Ito", "Jones", "Khan", "Lopez"]
COURSES = ["ENGL101", "MATH120", "BIOL110", "HIST201", "CHEM105", "PSYC100", "ECON202", "CSCI150"]


def _build(key: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    spec = CAMPUSES[key]
    rng = random.Random(key)
    bad = spec["bad"]
    students = []
    for n in range(spec["students"]):
        first, last = rng.choice(FIRST), rng.choice(LAST)
        students.append({"student_id": f"{key[0].upper()}{100000 + n}", "first_name": first, "last_name": last,
                         "email": f"{first}.{last}{n}@{key}.example.edu".lower(),
                         "gpa": f"{rng.uniform(1.8, 4.0):.2f}"})
    enrollments = [
        {"student_id": s["student_id"], "course_code": course, "term": spec["terms"][term],
         "credit_hours": rng.choice(["3", "3", "4"])}
        for s in students for term in TERMS for course in rng.sample(COURSES, 2)
    ]
    picks = iter(rng.sample(range(len(students)), bad["missing_id"] + bad["duplicate_id"] + bad["bad_email"]))
    for _ in range(bad["missing_id"]):
        students[next(picks)]["student_id"] = ""
    repeats = [dict(students[next(picks)]) for _ in range(bad["duplicate_id"])]
    for _ in range(bad["bad_email"]):
        row = students[next(picks)]
        row["email"] = row["email"].replace("@", " at ")
    for n in range(bad["orphan"]):
        enrollments.append({"student_id": f"X{900000 + n}", "course_code": rng.choice(COURSES),
                            "term": spec["terms"]["2026FA"], "credit_hours": "3"})
    rename = spec["columns"]
    return (pd.DataFrame(students + repeats).rename(columns=rename),
            pd.DataFrame(enrollments).rename(columns=rename))


@lru_cache
def csv_files(key: str) -> dict[str, str]:
    students, enrollments = _build(key)
    return {"students": students.to_csv(index=False), "enrollments": enrollments.to_csv(index=False)}


def read(key: str, name: str) -> pd.DataFrame:
    return pd.read_csv(io.StringIO(csv_files(key)[name]), dtype=str, keep_default_na=False)


def control_totals(key: str) -> dict[str, int]:
    """What the campus registrar reports for the same files: row counts and total credit hours."""
    students, enrollments = read(key, "students"), read(key, "enrollments")
    hours = enrollments[CAMPUSES[key]["columns"]["credit_hours"]].astype(int).sum()
    return {"students": len(students), "enrollments": len(enrollments), "credit_hours": int(hours)}
