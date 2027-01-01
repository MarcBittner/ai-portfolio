"""Who confirmed or changed which fact, per visitor. SQLite here; the file is thrown away at each start."""

import os
import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

SCHEMA = (Path(__file__).parent / "schema.sql").read_text()
INSERT = ("INSERT INTO fact_change (visitor, case_id, seq, field, old_value, new_value, action, changed_by, "
          "changed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)")
SELECT = ("SELECT seq, field, old_value, new_value, action, changed_by, changed_at FROM fact_change "
          "WHERE visitor = ? AND case_id = ? ORDER BY seq")
DELETE = "DELETE FROM fact_change WHERE visitor = ?"
MOST_ROWS = 5000
MOST_PER_FOLDER = 100


class Store:
    def __init__(self, path: str | None = None):
        path = path or os.environ.get("CLAIM_DB", "/tmp/claimtrace.db")
        Path(path).unlink(missing_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute(SCHEMA)
        self.lock = threading.Lock()

    def changes(self, visitor: str, case_id: str) -> list[dict]:
        with self.lock:
            rows = self.db.execute(SELECT, (visitor, case_id)).fetchall()
        keys = ("seq", "field", "old", "new", "action", "by", "at")
        return [dict(zip(keys, row)) for row in rows]

    def add(self, visitor: str, case_id: str, field: str, old: str | None, new: str, action: str) -> bool:
        now = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        with self.lock:
            seq = 1 + len(self.db.execute(SELECT, (visitor, case_id)).fetchall())
            if seq > MOST_PER_FOLDER:
                return False
            if self.db.execute("SELECT COUNT(*) FROM fact_change").fetchone()[0] >= MOST_ROWS:
                self.db.execute("DELETE FROM fact_change")
            self.db.execute(INSERT, (visitor, case_id, seq, field, old, new, action, "You", now))
        return True

    def reset(self, visitor: str) -> None:
        with self.lock:
            self.db.execute(DELETE, (visitor,))
