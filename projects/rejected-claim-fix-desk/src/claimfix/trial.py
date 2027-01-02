"""The eight-week trial, made up by a seeded generator, and the tables the SQL files read."""

import random
import sqlite3
from pathlib import Path

SQL = Path(__file__).parent / "sql"
SEED = 20270104
WEEKS = 8

# kind: repairs drafted and checked, wrong among them, bills passed on to a person
DESIGN = {1: (412, 3, 80), 2: (64, 0, 20), 3: (520, 19, 150), 4: (388, 2, 40), 5: (230, 7, 96), 6: (305, 1, 150)}

# All made up. Minutes to do one bill of a kind by hand, and to check one drafted repair of it.
HAND_MINUTES = {1: 18, 2: 12, 3: 22, 4: 20, 5: 24, 6: 20}
CHECK_MINUTES = {1: 4, 2: 4, 3: 4, 4: 4, 5: 4, 6: 8}
REWORK_MINUTES = 30
WAGE_PER_HOUR = 26.0
MODEL_PRICE = 0.02
SAMPLE = 0.1
# The share of wrong repairs assumed for a kind that has turned bad.
TURNED_BAD = 0.05


def sql(name):
    return (SQL / f"{name}.sql").read_text()


def make_database():
    rng = random.Random(SEED)
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.executescript(sql("schema"))
    for kind, (drafted, wrong, passed) in DESIGN.items():
        outcomes = ["wrong"] * wrong + ["right"] * (drafted - wrong) + ["passed"] * passed
        rng.shuffle(outcomes)
        db.executemany("INSERT INTO trial VALUES (?, ?, ?)",
                       [(kind, 1 + i * WEEKS // len(outcomes), o) for i, o in enumerate(outcomes)])
        db.execute("INSERT INTO assumption VALUES (?, ?, ?)", (kind, HAND_MINUTES[kind], CHECK_MINUTES[kind]))
    return db
