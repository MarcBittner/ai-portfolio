"""Invented home health extracts, generated from fixed seeds."""

import math
import random
import sqlite3

SOURCES = ("north", "south", "west")

SCHEMA = """
CREATE TABLE episodes(episode_id INTEGER PRIMARY KEY, batch TEXT, source TEXT, age INTEGER, weight REAL,
  prior_hosp INTEGER, high_risk_meds INTEGER, hospitalized INTEGER);
CREATE TABLE visits(episode_id INTEGER, status TEXT);
CREATE INDEX visits_ep ON visits(episode_id);
"""


def database() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.executescript(SCHEMA)
    add_batch(db, "history", 1500, 7)
    return db


def add_batch(db, batch: str, n: int, seed: int, kg_source: str | None = None, new_status: str | None = None) -> None:
    rng = random.Random(seed)
    start = db.execute("SELECT COALESCE(MAX(episode_id), 1000) FROM episodes").fetchone()[0] + 1
    for eid in range(start, start + n):
        source = rng.choice(SOURCES)
        age = int(min(98, max(45, rng.gauss(76, 9))))
        weight = round(min(320, max(95, rng.gauss(172, 32))))
        prior = rng.choices([0, 1, 2, 3], [60, 24, 11, 5])[0]
        meds = rng.choices([0, 1, 2, 3, 4], [35, 30, 20, 10, 5])[0]
        statuses = rng.choices(["completed", "missed", "cancelled"], [82, 9, 9], k=rng.randint(4, 12))
        missed = statuses.count("missed")
        z = -3.4 + 0.05 * (age - 76) + 1.0 * prior + 0.45 * meds + 0.7 * missed - 0.008 * (weight - 172)
        label = int(rng.random() < 1 / (1 + math.exp(-z)))
        if source == kg_source:
            weight = round(weight * 0.4536)
        if new_status:
            statuses = [new_status if s == "missed" and rng.random() < 0.8 else s for s in statuses]
        if rng.random() < 0.06:
            weight = None
        db.execute("INSERT INTO episodes VALUES(?,?,?,?,?,?,?,?)", (eid, batch, source, age, weight, prior, meds, label))
        db.executemany("INSERT INTO visits VALUES(?,?)", [(eid, s) for s in statuses])
    db.commit()
