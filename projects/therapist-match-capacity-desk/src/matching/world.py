"""Invented therapists, members and past matches, held in SQLite."""
import math
import random
import sqlite3

STATES = ["CA", "TX", "NY", "FL"]
CONCERNS = ["anxiety", "depression", "relationships", "grief", "trauma"]
LANGS = ["English", "Spanish"]
FORMATS = ["video", "phone", "chat"]
TIMES = ["morning", "daytime", "evening"]
NAMES = ["Avery", "Blake", "Carmen", "Devon", "Elena", "Farid", "Grace", "Hiro", "Imani", "Jonah", "Kavya", "Luis", "Mara", "Nadia",
         "Owen", "Priya", "Quinn", "Rosa", "Sami", "Tessa", "Uma", "Victor", "Wren", "Ximena", "Yara", "Zane"]

SCHEMA = """
CREATE TABLE therapist(id INTEGER PRIMARY KEY, name TEXT, years INTEGER, open_slots INTEGER);
CREATE TABLE therapist_tag(therapist_id INTEGER, kind TEXT, value TEXT);
CREATE TABLE member(id INTEGER PRIMARY KEY, state TEXT, language TEXT, concern TEXT, format TEXT, time TEXT, waiting_days INTEGER);
CREATE TABLE past_match(member_id INTEGER, therapist_id INTEGER, week INTEGER, sessions INTEGER, stayed INTEGER);
CREATE INDEX tag ON therapist_tag(therapist_id, kind, value);
CREATE INDEX pm ON past_match(therapist_id, week);
"""


def make_therapist(rng, tid):
    return {
        "id": tid,
        "name": f"{NAMES[tid % len(NAMES)]} {chr(65 + (tid * 7 + tid // 26) % 26)}.",
        "years": rng.randint(1, 25),
        "open_slots": rng.choice([0, 0, 1, 1, 2]),
        "state": rng.sample(STATES, rng.choice([1, 1, 2])),
        "language": ["English"] + (["Spanish"] if rng.random() < 0.3 else []),
        "concern": rng.sample(CONCERNS, 2),
        "format": rng.sample(FORMATS, rng.choice([1, 2, 3])),
        "time": rng.sample(TIMES, rng.choice([1, 2])),
        "warmth": rng.gauss(0, 0.6),
    }


def make_member(rng, mid):
    return {
        "id": mid,
        "state": rng.choice(STATES),
        "language": "Spanish" if rng.random() < 0.15 else "English",
        "concern": rng.choice(CONCERNS),
        "format": rng.choices(FORMATS, [6, 2, 2])[0],
        "time": rng.choices(TIMES, [2, 3, 5])[0],
        "waiting_days": rng.randint(0, 6),
    }


def eligible(m, t):
    return m["state"] in t["state"] and m["language"] in t["language"]


def true_stay_probability(m, t):
    """The simulator's hidden truth. Models never see it; only past outcomes."""
    z = -1.0
    z += 1.3 * (m["concern"] in t["concern"])
    z += 1.1 * (m["time"] in t["time"])
    z += 0.6 * (m["format"] in t["format"])
    z += t["warmth"]
    z += 0.7 * (m["concern"] == "trauma" and m["concern"] in t["concern"] and t["years"] >= 8)
    z -= 0.5 * (m["concern"] == "trauma" and t["years"] < 4)
    return 1 / (1 + math.exp(-z))


def build(seed=7, therapists=60, history=9000, queue=40):
    rng = random.Random(seed)
    ts = [make_therapist(rng, i) for i in range(therapists)]
    db = sqlite3.connect(":memory:", check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    for t in ts:
        db.execute("INSERT INTO therapist VALUES(?,?,?,?)", (t["id"], t["name"], t["years"], t["open_slots"]))
        db.executemany("INSERT INTO therapist_tag VALUES(?,?,?)", [(t["id"], k, v) for k in ("state", "language", "concern", "format", "time") for v in t[k]])
    waiting = [make_member(rng, i) for i in range(queue)]
    past = [make_member(rng, queue + i) for i in range(history)]
    for m in waiting + past:
        db.execute("INSERT INTO member VALUES(:id,:state,:language,:concern,:format,:time,:waiting_days)", m)
    for i, m in enumerate(past):
        pool = [t for t in ts if eligible(m, t)]
        if not pool:
            continue
        t = rng.choice(pool)
        stayed = int(rng.random() < true_stay_probability(m, t))
        sessions = rng.randint(4, 14) if stayed else rng.randint(1, 3)
        db.execute("INSERT INTO past_match VALUES(?,?,?,?,?)", (m["id"], t["id"], i * 52 // history, sessions, stayed))
    db.commit()
    return db, ts, waiting
