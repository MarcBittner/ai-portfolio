"""A tiny event registration service, written twice: as the pull request has it, and fixed.

The first version is deliberately vulnerable. It only ever touches an in-memory database and an in-memory file table.
"""

import hashlib
import html
import posixpath
import sqlite3

FILES = {
    "/srv/badges/standard.svg": "<svg>standard badge</svg>",
    "/srv/badges/speaker.svg": "<svg>speaker badge</svg>",
    "/srv/app/settings.env": "DB_PASSWORD=example-not-a-real-secret",
}
ATTENDEES = [
    (101, "summit-24", "Ana Ruiz", "ana@example.com", "vegan meal"),
    (102, "summit-24", "Ben Ito", "ben@example.com", "wheelchair access"),
    (201, "expo-24", "Cleo Park", "cleo@example.com", "passport X0000000"),
]


def database():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE attendee (id INTEGER PRIMARY KEY, event TEXT, name TEXT, email TEXT, notes TEXT)")
    db.executemany("INSERT INTO attendee VALUES (?,?,?,?,?)", ATTENDEES)
    return db


def search_vulnerable(db, event, q):
    sql = f"SELECT name, email FROM attendee WHERE event = '{event}' AND name LIKE '%{q}%'"
    return [list(r) for r in db.execute(sql)]


def search_fixed(db, event, q):
    sql = "SELECT name, email FROM attendee WHERE event = ? AND name LIKE ?"
    return [list(r) for r in db.execute(sql, (event, f"%{q}%"))]


def record_vulnerable(db, session_event, attendee_id):
    row = db.execute("SELECT name, email, notes FROM attendee WHERE id = ?", (attendee_id,)).fetchone()
    return list(row) if row else None


def record_fixed(db, session_event, attendee_id):
    row = db.execute("SELECT name, email, notes FROM attendee WHERE id = ? AND event = ?", (attendee_id, session_event)).fetchone()
    return list(row) if row else None


def template_vulnerable(name):
    return FILES.get(posixpath.normpath(posixpath.join("/srv/badges", name)))


def template_fixed(name):
    path = posixpath.normpath(posixpath.join("/srv/badges", name))
    if not path.startswith("/srv/badges/"):
        return None
    return FILES.get(path)


def badge_vulnerable(display_name):
    return f"<div class='badge'>{display_name}</div>"


def badge_fixed(display_name):
    return f"<div class='badge'>{html.escape(display_name)}</div>"


def cache_key(event, page):
    return hashlib.md5(f"{event}:{page}".encode(), usedforsecurity=False).hexdigest()
