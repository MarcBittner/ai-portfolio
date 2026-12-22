"""Invented voter outreach data: the old warehouse, the landed export files and the new load.

SQLite stands in for both warehouses so every check is a real query.
"""

import json
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

POLICY = json.loads((Path(__file__).parent / "policy.json").read_text())
LAST_DAY = date(2026, 10, 31)
DAYS = 120
STATES = ["AZ", "GA", "MI", "NC", "PA", "WI"]
CHANNELS = ["door knock", "phone call", "text"]
RESULTS = ["talked", "no answer", "left note", "wrong number"]
LOADER_VERSION = {"original": "load_contacts.sql@v1", "fixed": "load_contacts.sql@v2"}

# The first draft treats two tries on one voter, channel and day as a duplicate delivery.
# A file delivered twice repeats attempt_id, which is the real key.
LOAD_SQL = """
CREATE TABLE new_{name} AS
SELECT attempt_id, voter_id, state, attempted_at, attempted_on, channel, result,
       source_file, '{version}' AS loader
FROM (SELECT *, ROW_NUMBER() OVER (PARTITION BY {key} ORDER BY attempted_at, source_file) AS n
      FROM landed)
WHERE n = 1
"""


def build() -> sqlite3.Connection:
    rng = random.Random(2026)
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(
        """
        CREATE TABLE voters (voter_id INTEGER PRIMARY KEY, state TEXT, first_name TEXT,
                             phone TEXT, email TEXT);
        CREATE TABLE old_contacts (attempt_id TEXT PRIMARY KEY, voter_id INTEGER, state TEXT,
                                   attempted_at TEXT, attempted_on TEXT, channel TEXT, result TEXT);
        CREATE TABLE landed (attempt_id TEXT, voter_id INTEGER, state TEXT, attempted_at TEXT,
                             attempted_on TEXT, channel TEXT, result TEXT, source_file TEXT);
        """
    )
    names = ["Ana", "Ben", "Cruz", "Dee", "Eli", "Fay", "Gus", "Hana"]
    voters = [
        (i, rng.choice(STATES), rng.choice(names), f"555-01{rng.randrange(100):02d}", f"v{i}@example.org")
        for i in range(1, 4001)
    ]
    db.executemany("INSERT INTO voters VALUES (?,?,?,?,?)", voters)

    attempts = []
    for offset in range(DAYS - 1, -1, -1):
        day = (LAST_DAY - timedelta(days=offset)).isoformat()
        for _ in range(rng.randrange(360, 440)):
            voter = voters[rng.randrange(len(voters))]
            channel = rng.choice(CHANNELS)
            first = (voter[0], voter[1], f"{day}T{rng.randrange(13, 18):02d}:{rng.randrange(60):02d}Z")
            tries = [first]
            if offset < 14 and rng.random() < 0.08:
                tries.append((voter[0], voter[1], f"{day}T{rng.randrange(19, 24):02d}:{rng.randrange(60):02d}Z"))
            for voter_id, state, at in tries:
                number = f"CA-{len(attempts) + 1:06d}"
                attempts.append((number, voter_id, state, at, day, channel, rng.choice(RESULTS)))
    db.executemany("INSERT INTO old_contacts VALUES (?,?,?,?,?,?,?)", attempts)
    landed = [(*a, f"gs://outreach-landing/contacts/{a[4]}.csv") for a in attempts]
    landed += [(*a[:7], a[7].replace(".csv", "-resent.csv")) for a in landed if a[4] == "2026-10-24"]
    db.executemany("INSERT INTO landed VALUES (?,?,?,?,?,?,?,?)", landed)

    db.execute(LOAD_SQL.format(name="original", version=LOADER_VERSION["original"],
                               key="voter_id, channel, attempted_on"))
    db.execute(LOAD_SQL.format(name="fixed", version=LOADER_VERSION["fixed"], key="attempt_id"))
    db.executescript(
        """
        CREATE INDEX i_original ON new_original (attempt_id);
        CREATE INDEX i_fixed ON new_fixed (attempt_id);
        CREATE VIEW partner_voters_open AS SELECT voter_id, state, first_name, phone, email FROM voters;
        CREATE VIEW partner_voters_masked AS
          SELECT voter_id, state, first_name, NULL AS phone, NULL AS email FROM voters;
        """
    )
    db.commit()
    return db
