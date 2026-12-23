"""Compile a structured question to SQL. No model writes SQL: same question, same text."""

import sqlite3

from .check import ancestors
from .data import CHAMBERS, COLUMNS, GRADES

MEASURES = {
    "lots": ("COUNT(*)", "lots"),
    "particles": ("ROUND(AVG(l.particles), 1)", "average particles"),
    "cd": ("ROUND(AVG(l.cd) / 10.0, 1)", "average CD nm"),
    "queue": ("MAX(l.queue_hours)", "longest queue hours"),
}
GROUPS = {"chamber": "l.chamber", "tool": "c.tool", "grade": "l.grade", "step": "l.step"}
CLASSES = ("lot", "high_reliability") + GRADES
VERDICTS = ("any", "hold", "release", "rework", "measure", "conflict")


def compile_sql(measure: str, group: str, lot_class: str, verdict: str, lots: list[dict]):
    if measure not in MEASURES or group not in GROUPS:
        raise ValueError("unknown measure or grouping")
    if lot_class not in CLASSES or verdict not in VERDICTS:
        raise ValueError("unknown lot class or verdict")
    expr, label = MEASURES[measure]
    where, params = [], []
    grades = [g for g in GRADES if lot_class in ancestors(g)]
    if len(grades) < len(GRADES):
        where.append(f"l.grade IN ({', '.join('?' * len(grades))})")
        params += grades
    if verdict != "any":
        # The verdict comes from the reasoner; SQL only receives the lot ids it proved.
        ids = [x["lot_id"] for x in lots if x["verdict"] == verdict]
        where.append(f"l.lot_id IN ({', '.join('?' * len(ids))})" if ids else "0")
        params += ids
    sql = f'SELECT {GROUPS[group]} AS {group}, {expr} AS "{label}"\nFROM lots l'
    if group == "tool":
        sql += "\nJOIN chambers c ON c.chamber = l.chamber"
    if where:
        sql += "\nWHERE " + "\n  AND ".join(where)
    sql += "\nGROUP BY 1\nORDER BY 1"
    return sql, params


def run(sql: str, params: list, lots: list[dict]) -> dict:
    db = sqlite3.connect(":memory:")
    try:
        db.execute(f"CREATE TABLE lots ({', '.join(COLUMNS)})")
        db.execute("CREATE TABLE chambers (chamber, tool)")
        marks = ", ".join("?" * len(COLUMNS))
        db.executemany(f"INSERT INTO lots VALUES ({marks})", [[x[c] for c in COLUMNS] for x in lots])
        db.executemany("INSERT INTO chambers VALUES (?, ?)", CHAMBERS.items())
        cur = db.execute(sql, params)
        return {"columns": [d[0] for d in cur.description], "rows": cur.fetchall()}
    finally:
        db.close()
