"""Synthetic month of controlled-substance cabinet activity. Every clinician and event is invented."""

from __future__ import annotations

import random
import sqlite3

PERIOD_DAYS = 30
DRUGS = ["fentanyl 100 mcg", "hydromorphone 1 mg", "oxycodone 5 mg", "morphine 4 mg"]
UNITS = {"ICU": range(111, 119), "Med-Surg": range(207, 215), "ED": range(305, 313)}

# clinician -> (dispense count, planted behaviour)
PLANTED = {
    "RN-114": (64, {"unaccounted": 7}),
    "RN-209": (52, {"override": 19}),
    "RN-307": (58, {"late_waste": 9}),
    "RN-212": (49, {"after_discharge": 5, "unaccounted": 4}),
    "RN-117": (118, {}),  # busiest by far and fully reconciled: volume alone must not flag
}

SCHEMA = """
CREATE TABLE clinicians (id TEXT PRIMARY KEY, unit TEXT NOT NULL);
CREATE TABLE dispenses (
  id INTEGER PRIMARY KEY, clinician_id TEXT NOT NULL REFERENCES clinicians(id), drug TEXT NOT NULL,
  day INTEGER NOT NULL, doses INTEGER NOT NULL, override INTEGER NOT NULL, after_discharge INTEGER NOT NULL);
CREATE TABLE outcomes (
  dispense_id INTEGER NOT NULL REFERENCES dispenses(id), kind TEXT NOT NULL,
  doses INTEGER NOT NULL, minutes_after INTEGER NOT NULL);
CREATE INDEX idx_dispense_clinician ON dispenses(clinician_id);
CREATE INDEX idx_outcome_dispense ON outcomes(dispense_id);
"""


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    seed(conn)
    return conn


def seed(conn: sqlite3.Connection, rng_seed: int = 7) -> None:
    rng = random.Random(rng_seed)
    next_id = 1
    for unit, numbers in UNITS.items():
        for n in numbers:
            cid = f"RN-{n}"
            conn.execute("INSERT INTO clinicians VALUES (?,?)", (cid, unit))
            count, planted = PLANTED.get(cid, (rng.randint(40, 62), {}))
            order = rng.sample(range(count), count)
            take = iter(order)
            marks = {k: {next(take) for _ in range(v)} for k, v in planted.items()}
            if "override" not in planted:
                marks["override"] = set(rng.sample(range(count), rng.randint(2, 4)))
            if "late_waste" not in planted:
                marks["late_waste"] = set(rng.sample(order[-20:], rng.randint(0, 2)))
            for i in range(count):
                conn.execute(
                    "INSERT INTO dispenses VALUES (?,?,?,?,?,?,?)",
                    (next_id, cid, rng.choice(DRUGS), rng.randint(1, PERIOD_DAYS), 1,
                     int(i in marks["override"]), int(i in marks.get("after_discharge", ()))),
                )
                if i not in marks.get("unaccounted", ()):
                    if i in marks["late_waste"]:
                        kind, mins = "wasted", rng.randint(75, 240)
                    else:
                        kind = rng.choices(["administered", "wasted", "returned"], [86, 9, 5])[0]
                        mins = rng.randint(3, 45)
                    conn.execute("INSERT INTO outcomes VALUES (?,?,?,?)", (next_id, kind, 1, mins))
                next_id += 1
    conn.commit()
