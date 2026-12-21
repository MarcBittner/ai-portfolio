from __future__ import annotations

import sqlite3
import threading

from .hl7 import Record

SCHEMA = """
CREATE TABLE IF NOT EXISTS clinical_event (
  control_id TEXT PRIMARY KEY, source TEXT NOT NULL, kind TEXT NOT NULL, mrn TEXT NOT NULL,
  family TEXT NOT NULL, given TEXT NOT NULL, event_time TEXT NOT NULL,
  code TEXT NOT NULL, value TEXT NOT NULL, unit TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS quarantine (
  id INTEGER PRIMARY KEY AUTOINCREMENT, source TEXT NOT NULL, reason TEXT NOT NULL, raw TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS checkpoint (source TEXT PRIMARY KEY, next_page INTEGER NOT NULL);
"""


class CrashAfterWrites(Exception):
    pass


class Store:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)
        self._lock = threading.Lock()

    def load_page(
        self,
        source: str,
        page: int,
        good: list[Record],
        bad: list[tuple[str, str]],
        crash_after: int | None = None,
    ) -> tuple[int, int]:
        """One page = one transaction: rows, quarantine and checkpoint commit together or not at all."""
        with self._lock:
            return self._load_page(source, page, good, bad, crash_after)

    def _load_page(
        self,
        source: str,
        page: int,
        good: list[Record],
        bad: list[tuple[str, str]],
        crash_after: int | None,
    ) -> tuple[int, int]:
        inserted = 0
        self.db.execute("BEGIN")
        try:
            for r in good:
                cur = self.db.execute(
                    "INSERT OR IGNORE INTO clinical_event VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (r.control_id, source, r.kind, r.mrn, r.family, r.given, r.event_time,
                     r.code, r.value, r.unit),
                )
                inserted += cur.rowcount
                if crash_after is not None and inserted >= crash_after:
                    raise CrashAfterWrites
            for reason, raw in bad:
                self.db.execute("INSERT INTO quarantine(source,reason,raw) VALUES (?,?,?)",
                                (source, reason, raw))
            self.db.execute("INSERT OR REPLACE INTO checkpoint VALUES (?,?)", (source, page + 1))
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        return inserted, len(good) - inserted

    def next_page(self, source: str) -> int:
        row = self.db.execute("SELECT next_page FROM checkpoint WHERE source=?", (source,)).fetchone()
        return int(row[0]) if row else 0

    def counts(self) -> dict[str, int]:
        q = lambda t: int(self.db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])  # noqa: E731
        return {"events": q("clinical_event"), "quarantined": q("quarantine")}

    def rows(self, limit: int = 12) -> list[dict[str, str]]:
        cur = self.db.execute(
            "SELECT control_id,source,kind,mrn,family,event_time,code,value,unit "
            "FROM clinical_event ORDER BY control_id LIMIT ?", (limit,))
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, map(str, r), strict=True)) for r in cur.fetchall()]

    def quarantined(self) -> list[dict[str, str]]:
        cur = self.db.execute("SELECT source,reason,raw FROM quarantine ORDER BY id")
        return [{"source": s, "reason": r, "raw": raw.replace("\r", " / ")} for s, r, raw in cur]
