"""The only door to student data for people and AI tools. Every request is decided here and logged."""

from dataclasses import dataclass

import duckdb
import pandas as pd

from outcomes.sources import COURSES

SMALL_GROUP = 10
ROLES = ["AI assistant", "Instructor", "Program lead"]
GROUPS = {"university": "s.university", "course": "e.course", "term": "e.term"}
LIST_COLUMNS = {
    "Instructor": ["first_name", "last_name", "university", "status"],
    "Program lead": ["first_name", "last_name", "email", "university", "status"],
}
FROM = "from fct_enrollment e join dim_student s using (student_id)"


@dataclass
class Answer:
    allowed: bool
    note: str
    sql: str = ""
    rows: pd.DataFrame | None = None


def counts(con: duckdb.DuckDBPyConnection, role: str, by: list[str]) -> Answer:
    if role not in ROLES or not by or any(g not in GROUPS for g in by):
        return Answer(False, "Pick a role and at least one grouping.")
    cols = ", ".join(f"{GROUPS[g]} as {g}" for g in by)
    sql = (f"select {cols}, count(*) as students, sum(e.completed) as completed {FROM} "
           f"group by {', '.join(by)} order by {', '.join(by)}")
    rows = con.execute(sql).df()
    small = rows.students < SMALL_GROUP
    rows = rows.astype({"students": "Int64", "completed": "Int64"})
    # A count of completers close to zero or to the group size identifies people too.
    edge = (~small) & ((rows.completed < 3) | (rows.students - rows.completed < 3)) & (rows.completed > 0)
    rows.loc[small, ["students", "completed"]] = pd.NA
    rows.loc[edge, "completed"] = pd.NA
    hidden = int(small.sum() + edge.sum())
    note = f"Totals only, no names. {hidden} group(s) had figures hidden because they could identify a student."
    return Answer(True, note, sql, rows)


def student_list(con: duckdb.DuckDBPyConnection, role: str, course: str) -> Answer:
    if course not in COURSES:
        return Answer(False, "Unknown course.")
    columns = LIST_COLUMNS.get(role)
    if not columns:
        return Answer(False, f"Refused: the {role} role can get totals only, never a list of students.")
    select = ", ".join(f"e.{c}" if c == "status" else f"s.{c}" for c in columns)
    sql = f"select {select} {FROM} where e.course = ? and not s.directory_opt_out order by s.last_name, s.first_name"
    rows = con.execute(sql, [course]).df()
    left_out = con.execute(f"select count(*) {FROM} where e.course = ? and s.directory_opt_out", [course]).fetchone()[0]
    note = f"Columns limited to what the {role} role needs. {left_out} student(s) who opted out are left off."
    return Answer(True, note, sql.replace("?", f"'{course}'"), rows)
