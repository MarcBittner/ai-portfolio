import pandas as pd

from campusdesk import rules

MAP = {"student_id": "ID", "first_name": "F", "last_name": "L", "email": "E", "gpa": "G",
       "course_code": "C", "term": "T", "credit_hours": "H"}


def students(*rows):
    return pd.DataFrame(rows, columns=["ID", "F", "L", "E", "G"])


def test_each_bad_student_row_gets_one_reason():
    frame = students(("1", "a", "b", "a@x.edu", "3.0"), ("", "a", "b", "a@x.edu", "3.0"),
                     ("1", "a", "b", "a@x.edu", "3.0"), ("2", "a", "b", "a at x.edu", "3.0"),
                     ("3", "a", "b", "a@x.edu", "4.7"))
    assert list(rules.check_students(frame, MAP)["reason"]) == [
        "", "Student ID is blank", "Student ID appears twice", "Email is not an address",
        "GPA is missing or outside 0 to 4"]


def test_enrollments_need_a_known_term_and_an_accepted_student():
    frame = pd.DataFrame([("1", "M1", "F26", "3"), ("1", "M1", "ZZ", "3"), ("9", "M1", "F26", "3"),
                          ("1", "M2", "F26", "x")], columns=["ID", "C", "T", "H"])
    out = rules.check_enrollments(frame, MAP, {"F26": "2026FA"}, {"1"})
    assert list(out["reason"]) == ["", "Term code ZZ has no crosswalk entry", "No accepted student with this ID",
                                   "Credit hours are missing or outside 0 to 12"]
    assert out.loc[0, "term"] == "2026FA"


def test_gate_fails_on_unmapped_field_and_hour_mismatch():
    rows = {"students": {"source": 100, "published": 99, "rejected": 1}}
    mapping = {k: v for k, v in MAP.items() if k != "gpa"}
    checks = rules.gate(rows, mapping, {"published": 10, "rejected": 1, "control": 12})
    assert [c["ok"] for c in checks] == [False, True, True, False]
