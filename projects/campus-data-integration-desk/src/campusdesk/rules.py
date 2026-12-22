"""Mapping and validation in pandas. Every source row ends up accepted or rejected with a reason."""

import pandas as pd

from .extracts import TARGET_FIELDS, TERMS

REJECT_LIMIT = 0.02
EMAIL = r"[^@\s]+@[^@\s]+\.[^@\s]+"


def apply_mapping(frame: pd.DataFrame, mapping: dict[str, str], dataset: str) -> pd.DataFrame:
    out = pd.DataFrame(index=frame.index)
    for field in TARGET_FIELDS[dataset]:
        column = mapping.get(field)
        out[field] = frame[column].str.strip() if column in frame.columns else ""
    return out


def _flag(reason: pd.Series, failed: pd.Series, text: str) -> pd.Series:
    return reason.mask((reason == "") & failed, text)


def check_students(frame: pd.DataFrame, mapping: dict[str, str]) -> pd.DataFrame:
    s = apply_mapping(frame, mapping, "students")
    gpa = pd.to_numeric(s["gpa"], errors="coerce")
    reason = pd.Series("", index=s.index)
    reason = _flag(reason, s["student_id"] == "", "Student ID is blank")
    reason = _flag(reason, s["student_id"].duplicated(), "Student ID appears twice")
    reason = _flag(reason, ~s["email"].str.fullmatch(EMAIL), "Email is not an address")
    if "gpa" in mapping:
        reason = _flag(reason, ~gpa.between(0, 4), "GPA is missing or outside 0 to 4")
    return s.assign(reason=reason)


def check_enrollments(frame: pd.DataFrame, mapping: dict[str, str], crosswalk: dict[str, str],
                      student_ids: set[str]) -> pd.DataFrame:
    e = apply_mapping(frame, mapping, "enrollments")
    term = e["term"].map(crosswalk).fillna("")
    hours = pd.to_numeric(e["credit_hours"], errors="coerce")
    reason = pd.Series("", index=e.index)
    reason = _flag(reason, ~term.isin(TERMS), "Term code " + e["term"] + " has no crosswalk entry")
    reason = _flag(reason, ~e["student_id"].isin(student_ids), "No accepted student with this ID")
    reason = _flag(reason, e.duplicated(["student_id", "course_code", "term"]), "Enrollment appears twice")
    reason = _flag(reason, ~hours.between(0, 12), "Credit hours are missing or outside 0 to 12")
    return e.assign(term=term.where(term != "", e["term"]), reason=reason)


def gate(dataset_rows: dict[str, dict], mapping: dict[str, str], hours: dict[str, int]) -> list[dict]:
    """The go-live checks. `dataset_rows` is the reconciliation returned by the database."""
    missing = [f for fields in TARGET_FIELDS.values() for f in fields if f not in mapping]
    checks = [{"check": "Every required field is mapped", "ok": not missing,
               "detail": "Not mapped: " + ", ".join(sorted(set(missing))) if missing else "All mapped"}]
    for name, r in dataset_rows.items():
        rate = r["rejected"] / r["source"] if r["source"] else 1.0
        checks.append({"check": f"{name.title()}: rejects at or under {REJECT_LIMIT:.0%}", "ok": rate <= REJECT_LIMIT,
                       "detail": f"{r['rejected']} of {r['source']} rows ({rate:.1%})"})
        balanced = r["source"] == r["published"] + r["rejected"]
        checks.append({"check": f"{name.title()}: source = published + rejected", "ok": balanced,
                       "detail": f"{r['source']} = {r['published']} + {r['rejected']}"})
    total = hours["published"] + hours["rejected"]
    checks.append({"check": "Credit hours match the registrar's total", "ok": total == hours["control"],
                   "detail": f"{hours['published']} published + {hours['rejected']} rejected = {total}, "
                             f"registrar {hours['control']}"})
    return checks
