"""The saved state: orders, the log of each, and the notes of which messages were already handled."""

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS orders (id TEXT PRIMARY KEY, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS handled (order_id TEXT, step TEXT, PRIMARY KEY (order_id, step));
"""


class Store:
    def __init__(self, path: Path):
        self.path = path
        with self.db() as db:
            db.executescript("PRAGMA journal_mode=WAL;" + SCHEMA)

    @contextmanager
    def db(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        try:
            yield db
        finally:
            db.close()

    def add(self, order: dict) -> None:
        with self.db() as db:
            db.execute("INSERT INTO orders VALUES (?, ?)", (order["id"], json.dumps(order)))

    def get(self, order_id: str) -> dict | None:
        with self.db() as db:
            row = db.execute("SELECT data FROM orders WHERE id = ?", (order_id,)).fetchone()
        return json.loads(row[0]) if row else None

    def change(self, order_id: str, edit, handled: str | None = None) -> dict | None:
        """Apply `edit` to the order. With `handled`, note that step in the same transaction."""
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT data FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not row:
                db.execute("ROLLBACK")
                return None
            order = json.loads(row[0])
            edit(order)
            db.execute("UPDATE orders SET data = ? WHERE id = ?", (json.dumps(order), order_id))
            if handled:
                db.execute("INSERT OR IGNORE INTO handled VALUES (?, ?)", (order_id, handled))
            db.execute("COMMIT")
        return order

    def was_handled(self, order_id: str, step: str) -> bool:
        with self.db() as db:
            query = "SELECT 1 FROM handled WHERE order_id = ? AND step = ?"
            return db.execute(query, (order_id, step)).fetchone() is not None

    def delete(self, order_id: str) -> None:
        with self.db() as db:
            db.execute("DELETE FROM orders WHERE id = ?", (order_id,))
            db.execute("DELETE FROM handled WHERE order_id = ?", (order_id,))

    def all(self) -> list[dict]:
        with self.db() as db:
            return [json.loads(r[0]) for r in db.execute("SELECT data FROM orders")]


def note(order: dict, text: str, customer: bool = False) -> None:
    entry = {"t": round(time.time() - order["placed"], 1), "text": text}
    order["customer" if customer else "log"].append(entry)
