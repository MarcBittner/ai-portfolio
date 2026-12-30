"""A made-up case log for a six-step prior authorization workflow, and which step is worth changing."""

import random
import sqlite3

# id, name, kind, minutes of work, hours waiting, share sent back
STEPS = [
    ("intake", "Log the fax or portal request", "rules", 4, 3.0, 0.03),
    ("read", "Read the clinic note and copy facts into the form", "reading", 14, 9.0, 0.19),
    ("criteria", "Check the facts against coverage criteria", "rules", 9, 4.0, 0.11),
    ("chase", "Ask the clinic for what is missing", "writing", 8, 22.0, 0.07),
    ("review", "Nurse decides on medical necessity", "judgement", 12, 11.0, 0.02),
    ("notify", "Send the determination letter", "writing", 5, 2.0, 0.02),
]

ADVICE = {
    "reading": ("AI drafts, a person confirms", 0.6, "Every value must quote the note, or it stays blank."),
    "writing": ("AI drafts, a person sends", 0.4, "Nothing leaves without a person."),
    "rules": ("Plain code, no model", 0.5, "A written rule is cheaper and testable."),
    "judgement": ("Keep with a person", 0.0, "A clinical decision is not automated."),
}

CASES = 240


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.execute("CREATE TABLE step_log (case_id INTEGER, step TEXT, minutes REAL, wait_hours REAL, sent_back INTEGER)")
    rng = random.Random(7)
    for case in range(CASES):
        for step, _, _, minutes, wait, back in STEPS:
            db.execute("INSERT INTO step_log VALUES (?,?,?,?,?)",
                       (case, step, minutes * rng.uniform(0.7, 1.3), wait * rng.uniform(0.5, 1.5), rng.random() < back))
    db.commit()
    return db


def rank(db: sqlite3.Connection, per_month: int) -> list[dict]:
    rows = {r[0]: r[1:] for r in db.execute(
        "SELECT step, AVG(minutes), AVG(wait_hours), AVG(sent_back) FROM step_log GROUP BY step")}
    out = []
    for step, name, kind, *_ in STEPS:
        minutes, wait, back = rows[step]
        hours = per_month * minutes * (1 + back) / 60
        action, share, why = ADVICE[kind]
        out.append({"id": step, "name": name, "kind": kind, "minutes": round(minutes, 1), "wait_hours": round(wait, 1),
                    "sent_back": round(back * 100), "hours": round(hours), "saved": round(hours * share),
                    "action": action, "why": why})
    return sorted(out, key=lambda s: -s["saved"])
