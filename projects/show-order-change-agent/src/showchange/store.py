"""One JSON document for each visitor, in SQLite. Writers of the same document queue up."""
import os
import sqlite3
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

from .world import World

KEEP = 300


class Gone(Exception):
    """This server does not know the visitor: it slept, or the copy was pruned."""


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(os.environ.get("TMPDIR") or tempfile.gettempdir()) / "show-order-change.db"
        self._locks = [threading.Lock() for _ in range(64)]
        with self._db() as c:
            c.execute("CREATE TABLE IF NOT EXISTS worlds (id TEXT PRIMARY KEY, doc TEXT NOT NULL, seen REAL NOT NULL)")

    @contextmanager
    def _db(self):
        c = sqlite3.connect(self.path, timeout=10)
        try:
            with c:
                yield c
        finally:
            c.close()

    @contextmanager
    def lock(self, visitor: str):
        with self._locks[hash(visitor) % 64]:
            yield

    def load(self, visitor: str) -> World:
        with self._db() as c:
            row = c.execute("SELECT doc FROM worlds WHERE id = ?", (visitor,)).fetchone()
        if not row:
            raise Gone
        try:
            return World.model_validate_json(row[0])
        except ValueError as e:  # written by an older version of the app
            raise Gone from e

    def save(self, visitor: str, world: World) -> None:
        with self._db() as c:
            c.execute("INSERT INTO worlds VALUES (?, ?, ?) ON CONFLICT(id) DO UPDATE SET doc = excluded.doc, "
                      "seen = excluded.seen", (visitor, world.model_dump_json(), time.time()))
            c.execute("DELETE FROM worlds WHERE id IN (SELECT id FROM worlds ORDER BY seen DESC LIMIT -1 OFFSET ?)",
                      (KEEP,))
