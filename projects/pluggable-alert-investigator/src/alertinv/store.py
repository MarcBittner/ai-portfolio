"""Time-oriented event store: one table, indexed on the questions an investigation asks (who or which address, and when)."""

import sqlite3
import threading
from dataclasses import astuple, fields

from alertinv.schema import Event

COLS = [f.name for f in fields(Event)]


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.lock = threading.Lock()
        self.db.execute(f"CREATE TABLE events ({', '.join(COLS)}, PRIMARY KEY (source, id))")
        self.db.execute("CREATE INDEX by_user ON events (user, ts)")
        self.db.execute("CREATE INDEX by_ip ON events (ip, ts)")

    def add(self, events: list[Event]) -> int:
        """Returns how many were new; redelivered records are ignored."""
        with self.lock:
            before = self.db.total_changes
            self.db.executemany(f"INSERT OR IGNORE INTO events VALUES ({','.join('?' * len(COLS))})", [astuple(e) for e in events])
            return self.db.total_changes - before

    def around(self, user: str, start: int, end: int, source: str) -> list[Event]:
        with self.lock:
            rows = self.db.execute(
                f"SELECT {', '.join(COLS)} FROM events WHERE user = ? AND ts BETWEEN ? AND ? AND source = ? ORDER BY ts",
                (user, start, end, source)).fetchall()
        return [Event(*r) for r in rows]

    def count(self, source: str) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM events WHERE source = ?", (source,)).fetchone()[0]
