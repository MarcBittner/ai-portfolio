"""The work log as a SQLite file. Volumes, minutes and waits are read back with plain SQL."""

import sqlite3
from contextlib import closing
from pathlib import Path

from . import data
from .judge import Step

NAMES = {"channel": "Sales channel", "approve": "Approval", "grade": "Condition grade", "minimum": "Minimum price",
         "visit": "Inspection visit", "export": "Export papers", "split": "Whole or split"}
FIELDS = ["category", "value_usd", "quantity", "age_years", "powers_on", "note"]

SCHEMA = """
CREATE TABLE item(case_id TEXT PRIMARY KEY, received_at TEXT, category TEXT, value_usd INTEGER,
                  quantity INTEGER, age_years INTEGER, powers_on TEXT, note TEXT);
CREATE TABLE event(case_id TEXT, activity TEXT, started_at TEXT, ended_at TEXT, person TEXT,
                   decision TEXT, reason TEXT);
CREATE TABLE double_check(case_id TEXT, activity TEXT, person TEXT, decision TEXT);
CREATE INDEX event_case ON event(case_id, activity);
"""

# Waiting is the gap since the step before ended; for the first step, since the request came in.
TIMES = """
WITH gaps AS (
  SELECT e.activity,
         julianday(e.started_at) - julianday(COALESCE(
           LAG(e.ended_at) OVER (PARTITION BY e.case_id ORDER BY e.started_at), i.received_at)) AS wait,
         (julianday(e.ended_at) - julianday(e.started_at)) * 1440 AS minutes,
         e.reason
  FROM event e JOIN item i USING (case_id)
), ranked AS (
  SELECT activity, wait, minutes, reason,
         ROW_NUMBER() OVER (PARTITION BY activity ORDER BY wait) AS place,
         COUNT(*) OVER (PARTITION BY activity) AS total
  FROM gaps
)
SELECT activity, total, AVG(minutes),
       AVG(CASE WHEN place IN ((total + 1) / 2, (total + 2) / 2) THEN wait END),
       AVG(CASE WHEN reason = '' THEN 0 ELSE length(reason) - length(replace(reason, ' ', '')) + 1 END)
FROM ranked GROUP BY activity
"""

CASES = """
SELECT i.case_id, date(e.started_at) AS date, i.category, i.value_usd, i.quantity, i.age_years,
       i.powers_on, i.note, e.decision, e.person
FROM event e JOIN item i USING (case_id)
WHERE e.activity = ? ORDER BY e.started_at
"""

PAIRS = """
SELECT e.decision, d.decision FROM double_check d
JOIN event e USING (case_id, activity) WHERE d.activity = ?
"""


def build(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    items, events, doubles = data.generate()
    with closing(sqlite3.connect(path)) as db, db:
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO item VALUES(?,?,?,?,?,?,?,?)", [
            (x["case_id"], x["received_at"].isoformat(" "), *(x[f] for f in FIELDS)) for x in items])
        db.executemany("INSERT INTO event VALUES(?,?,?,?,?,?,?)", [
            (case, step, a.isoformat(" "), b.isoformat(" "), who, decision, reason)
            for case, step, a, b, who, decision, reason in events])
        db.executemany("INSERT INTO double_check VALUES(?,?,?,?)", doubles)
    return path


def load(path):
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        months = db.execute("SELECT COUNT(DISTINCT strftime('%Y-%m', received_at)) FROM item").fetchone()[0]
        times = {row[0]: tuple(row)[1:] for row in db.execute(TIMES)}
        steps = []
        for step_id, *_ in data.STEPS:
            total, minutes, wait, words = times[step_id]
            cases = [dict(row) for row in db.execute(CASES, (step_id,))]
            steps.append(Step(
                id=step_id, name=NAMES[step_id], cases=cases,
                doubles=[tuple(row) for row in db.execute(PAIRS, (step_id,))],
                minutes=round(minutes), wait_days=round(wait, 1), per_month=total / months,
                free_text=True, person=cases[0]["person"], reason_words=words))
    return steps
