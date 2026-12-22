"""SQLite store, rebuilt from invented data on start and on reset."""
import os
import sqlite3
from contextlib import contextmanager

CANDIDATE, PREVIOUS = "RC-41", "RC-40"

SCHEMA = """
CREATE TABLE odd_condition (id TEXT PRIMARY KEY, name TEXT, lighting TEXT, weather TEXT, scope TEXT);
CREATE TABLE scenario (id TEXT PRIMARY KEY, condition_id TEXT, name TEXT, severity INT, exposure INT,
  pass_rate REAL, team TEXT);
CREATE TABLE plan (scenario_id TEXT, modality TEXT, min_runs INT);
CREATE TABLE run (scenario_id TEXT, build TEXT, modality TEXT, runs INT, passes INT, software_hash TEXT,
  map_version TEXT, criterion_version TEXT, latency_ms INT, note TEXT);
CREATE TABLE disposition (scenario_id TEXT PRIMARY KEY, outcome TEXT, reason TEXT);
CREATE TABLE mitigation (scenario_id TEXT PRIMARY KEY, action TEXT, note TEXT);
"""

CONDITIONS = [
    ("C1", "Unprotected left turn", "night", "dry", "current"),
    ("C2", "Curbside pickup zone", "day", "rain", "current"),
    ("C3", "Construction lane shift", "day", "dry", "current"),
    ("C4", "Mid-block pedestrian", "dusk", "dry", "current"),
    ("C5", "Highway merge", "day", "dry", "expansion"),
    ("C6", "Emergency vehicle approach", "night", "rain", "current"),
    ("C7", "Cyclist alongside", "day", "dry", "current"),
    ("C8", "School zone", "day", "dry", "current"),
]

# id, condition, name, severity 1-5, exposure 1-5, required pass rate, owning team
SCENARIOS = [
    ("S01", "C1", "Left turn across oncoming car at 40 mph", 5, 3, 0.98, "Planning"),
    ("S02", "C2", "Stop at curb beside a double-parked van", 3, 5, 0.97, "Mapping"),
    ("S03", "C3", "Cones shift the lane 1.2 m to the left", 3, 3, 0.98, "Perception"),
    ("S04", "C4", "Pedestrian steps out from behind a parked SUV", 5, 3, 0.98, "Prediction"),
    ("S05", "C5", "Merge into a short gap at 60 mph", 4, 2, 0.98, "Planning"),
    ("S06", "C6", "Ambulance approaching from a cross street", 4, 1, 0.97, "Perception"),
    ("S07", "C7", "Cyclist swerves around a drain grate", 5, 2, 0.98, "Prediction"),
    ("S08", "C8", "Child's ball rolls into the lane", 5, 2, 0.98, "Planning"),
]

MODALITIES = ("simulation", "closed_course", "on_road")
MIN_RUNS = {"simulation": 500, "closed_course": 20, "on_road": 20}
VEHICLE_LATENCY_MS = 150


def _runs():
    # passes per modality for the candidate build; None means the test was never executed
    candidate = {
        "S01": ((1000, 998), (40, 33), (30, 29)),
        "S02": ((800, 797), (30, 30), (30, 24)),
        "S03": ((900, 894), (30, 26), (25, 25)),
        "S04": ((1000, 962), (40, 36), (30, 27)),
        "S05": ((600, 596), None, (8, 8)),
        "S06": ((500, 494), (20, 20), (22, 22)),
        "S07": ((700, 695), (30, 30), (26, 26)),
        "S08": ((900, 896), (12, 12), (21, 21)),
    }
    previous = {"S01": (996, 40, 30), "S04": (998, 40, 30)}
    for sid, rows in candidate.items():
        for modality, row in zip(MODALITIES, rows):
            if row is None:
                continue
            latency = 80 if (sid == "S01" and modality == "simulation") else VEHICLE_LATENCY_MS
            map_version = "map-17" if (sid == "S02" and modality != "on_road") else "map-18"
            criterion = "gap-v3" if (sid == "S03" and modality == "closed_course") else "gap-v4"
            yield (sid, CANDIDATE, modality, *row, "a41f9c", map_version, criterion, latency, "")
        if sid in previous:
            for modality, passes, row in zip(MODALITIES, previous[sid], rows):
                runs = row[0]
                yield (sid, PREVIOUS, modality, runs, min(passes, runs), "9be207", "map-17", "gap-v4",
                       VEHICLE_LATENCY_MS, "")


def path() -> str:
    return os.environ.get("READINESS_DB", "/tmp/readiness.db")


@contextmanager
def connect():
    con = sqlite3.connect(path(), timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def reset() -> None:
    if os.path.exists(path()):
        os.remove(path())
    with connect() as con:
        con.executescript(SCHEMA)
        con.executemany("INSERT INTO odd_condition VALUES (?,?,?,?,?)", CONDITIONS)
        con.executemany("INSERT INTO scenario VALUES (?,?,?,?,?,?,?)", SCENARIOS)
        con.executemany("INSERT INTO plan VALUES (?,?,?)",
                        [(s[0], m, MIN_RUNS[m]) for s in SCENARIOS for m in MODALITIES])
        con.executemany("INSERT INTO run VALUES (?,?,?,?,?,?,?,?,?,?)", list(_runs()))
