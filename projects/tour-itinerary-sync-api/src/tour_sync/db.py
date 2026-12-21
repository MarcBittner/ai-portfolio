import sqlite3
import threading

SCHEMA = """
CREATE TABLE tours (id INTEGER PRIMARY KEY, name TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 1);
CREATE TABLE shows (
  id INTEGER PRIMARY KEY, tour_id INTEGER NOT NULL REFERENCES tours(id),
  city TEXT NOT NULL, airport TEXT NOT NULL, show_date TEXT NOT NULL, venue TEXT NOT NULL,
  rev INTEGER NOT NULL DEFAULT 1);
CREATE TABLE personnel (
  id INTEGER PRIMARY KEY, tour_id INTEGER NOT NULL REFERENCES tours(id),
  name TEXT NOT NULL, role TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 1);
CREATE TABLE legs (
  id INTEGER PRIMARY KEY, tour_id INTEGER NOT NULL REFERENCES tours(id),
  person_id INTEGER NOT NULL REFERENCES personnel(id),
  flight TEXT NOT NULL, origin TEXT NOT NULL, dest TEXT NOT NULL,
  depart TEXT NOT NULL, arrive TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'booked',
  rev INTEGER NOT NULL DEFAULT 1);
CREATE INDEX legs_person ON legs(person_id, depart);
CREATE TABLE changes (
  seq INTEGER PRIMARY KEY AUTOINCREMENT, entity TEXT NOT NULL, entity_id INTEGER NOT NULL,
  rev INTEGER NOT NULL, op TEXT NOT NULL, tour_id INTEGER NOT NULL);
CREATE TABLE provider_events (event_id TEXT PRIMARY KEY, flight TEXT NOT NULL, applied INTEGER NOT NULL);
"""

LOCK = threading.RLock()


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.executescript(SCHEMA)
    return con


def log_change(con, entity, entity_id, rev, op, tour_id):
    con.execute(
        "INSERT INTO changes(entity, entity_id, rev, op, tour_id) VALUES (?,?,?,?,?)",
        (entity, entity_id, rev, op, tour_id),
    )


SEED = {
    "tour": "Meridian World Tour",
    "shows": [
        ("Chicago", "ORD", "2027-03-04", "United Center"),
        ("Toronto", "YYZ", "2027-03-07", "Scotiabank Arena"),
        ("New York", "JFK", "2027-03-11", "Madison Square Garden"),
    ],
    "people": [("Dana Reyes", "Tour manager"), ("Sam Okafor", "FOH engineer"), ("Lee Park", "Lighting")],
    "legs": [
        (0, "UA 1182", "LAX", "ORD", "2027-03-03T09:10", "2027-03-03T15:05"),
        (1, "UA 1182", "LAX", "ORD", "2027-03-03T09:10", "2027-03-03T15:05"),
        (2, "AA 2214", "LAX", "ORD", "2027-03-03T11:40", "2027-03-03T17:30"),
        (0, "AC 0734", "ORD", "YYZ", "2027-03-06T10:00", "2027-03-06T12:30"),
        (1, "AC 0734", "ORD", "YYZ", "2027-03-06T10:00", "2027-03-06T12:30"),
        (0, "DL 0455", "YYZ", "JFK", "2027-03-10T14:20", "2027-03-10T15:55"),
        (1, "DL 0455", "YYZ", "JFK", "2027-03-10T14:20", "2027-03-10T15:55"),
    ],
}


def reset(con):
    with LOCK:
        for t in ("changes", "provider_events", "legs", "personnel", "shows", "tours"):
            con.execute(f"DELETE FROM {t}")
        con.execute("DELETE FROM sqlite_sequence")
        seed(con)


def seed(con):
    with LOCK:
        cur = con.execute("INSERT INTO tours(name) VALUES (?)", (SEED["tour"],))
        tid = cur.lastrowid
        log_change(con, "tour", tid, 1, "create", tid)
        for city, ap, d, venue in SEED["shows"]:
            sid = con.execute(
                "INSERT INTO shows(tour_id, city, airport, show_date, venue) VALUES (?,?,?,?,?)",
                (tid, city, ap, d, venue),
            ).lastrowid
            log_change(con, "show", sid, 1, "create", tid)
        pids = []
        for name, role in SEED["people"]:
            pid = con.execute(
                "INSERT INTO personnel(tour_id, name, role) VALUES (?,?,?)", (tid, name, role)
            ).lastrowid
            pids.append(pid)
            log_change(con, "person", pid, 1, "create", tid)
        for idx, flight, o, d, dep, arr in SEED["legs"]:
            lid = con.execute(
                "INSERT INTO legs(tour_id, person_id, flight, origin, dest, depart, arrive)"
                " VALUES (?,?,?,?,?,?,?)",
                (tid, pids[idx], flight, o, d, dep, arr),
            ).lastrowid
            log_change(con, "leg", lid, 1, "create", tid)
