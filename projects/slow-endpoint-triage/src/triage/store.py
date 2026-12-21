"""SQLite adapter behind the PartnerStore port, seeded deterministically."""

from __future__ import annotations

import random
import sqlite3
import threading
from dataclasses import dataclass

PARTNERS = 120
EVENTS = 30000
WINDOWS_PER_PARTNER = 6
DAY = 86400
T0 = 1_700_000_000


@dataclass(frozen=True)
class Rate:
    start: int
    end: int
    pct: float


class SqliteStore:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False)
        self.lock = threading.Lock()
        self.queries = 0
        self.db.set_trace_callback(self._count)
        self._seed()

    def _count(self, sql: str) -> None:
        if sql.lstrip().upper().startswith("SELECT"):
            self.queries += 1

    def _seed(self) -> None:
        rnd = random.Random(7)
        d = self.db
        d.execute("CREATE TABLE partner (id INTEGER PRIMARY KEY, name TEXT NOT NULL)")
        d.execute("CREATE TABLE event (id INTEGER PRIMARY KEY, partner_id INTEGER NOT NULL, ts INTEGER NOT NULL, cents INTEGER NOT NULL)")
        d.execute("CREATE TABLE rate (partner_id INTEGER NOT NULL, start INTEGER NOT NULL, end INTEGER NOT NULL, pct REAL NOT NULL)")
        d.executemany("INSERT INTO partner VALUES (?, ?)", [(i, f"Partner {i:03d}") for i in range(1, PARTNERS + 1)])
        events = []
        for i in range(EVENTS):
            pid = min(PARTNERS, 1 + int(rnd.paretovariate(1.2)) % PARTNERS)
            events.append((i + 1, pid, T0 + rnd.randrange(0, 180 * DAY), rnd.randrange(500, 40000)))
        d.executemany("INSERT INTO event VALUES (?, ?, ?, ?)", events)
        width = 180 * DAY // WINDOWS_PER_PARTNER
        rates = []
        for pid in range(1, PARTNERS + 1):
            for w in range(WINDOWS_PER_PARTNER):
                rates.append((pid, T0 + w * width, T0 + (w + 1) * width, round(rnd.choice([4, 5, 6, 8, 10, 12]) / 100, 2)))
        d.executemany("INSERT INTO rate VALUES (?, ?, ?, ?)", rates)
        d.commit()

    def has_index(self) -> bool:
        return self.db.execute("SELECT 1 FROM sqlite_master WHERE name='event_partner'").fetchone() is not None

    def set_index(self, on: bool) -> None:
        self.db.execute("CREATE INDEX IF NOT EXISTS event_partner ON event(partner_id)" if on else "DROP INDEX IF EXISTS event_partner")

    def partners(self) -> list[tuple[int, str]]:
        return self.db.execute("SELECT id, name FROM partner ORDER BY id").fetchall()

    def events_for(self, partner_id: int) -> list[tuple[int, int]]:
        return self.db.execute("SELECT ts, cents FROM event WHERE partner_id = ?", (partner_id,)).fetchall()

    def totals(self) -> list[tuple[int, str, int, int]]:
        return self.db.execute(
            "SELECT p.id, p.name, COUNT(e.id), COALESCE(SUM(e.cents), 0) FROM partner p "
            "LEFT JOIN event e ON e.partner_id = p.id GROUP BY p.id ORDER BY p.id"
        ).fetchall()

    def rates(self) -> list[tuple[int, int, int, float]]:
        return self.db.execute("SELECT partner_id, start, end, pct FROM rate ORDER BY partner_id, start").fetchall()

    def all_events(self) -> list[tuple[int, int, int]]:
        return self.db.execute("SELECT partner_id, ts, cents FROM event ORDER BY id").fetchall()
