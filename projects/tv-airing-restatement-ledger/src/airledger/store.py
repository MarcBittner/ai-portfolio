"""The append-only message log in SQLite."""
import json
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from .messages import Bad, parse

HERE = Path(__file__).parent
WINNERS = (HERE / "winners.sql").read_text()
MAX_DELIVERIES = 400
MAX_BYTES = 200_000
MAX_SPOTS = 1_500
KEEP = 300
LIMITS = (f"This page holds {MAX_DELIVERIES} messages, {MAX_SPOTS:,} logged spots or {MAX_BYTES // 1000} KB. "
          "Nothing from this step was filed. Reset the sample data to go on.")


class Full(ValueError):
    pass


class Store:
    def __init__(self, path: str):
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("PRAGMA journal_mode=WAL; PRAGMA synchronous=OFF; PRAGMA foreign_keys=ON;")
        self.db.executescript((HERE / "schema.sql").read_text())

    def all(self, sql: str, *args) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args)]

    def one(self, sql: str, *args) -> dict | None:
        return next(iter(self.all(sql, *args)), None)

    def transaction(self):
        return _Transaction(self)

    def open(self, started: str = "empty") -> str:
        w = secrets.token_urlsafe(12)
        with self.transaction() as db:
            db.execute("INSERT INTO workspace VALUES (?, ?, ?)", (w, time.time(), started))
            db.execute("DELETE FROM workspace WHERE id NOT IN (SELECT id FROM workspace ORDER BY used DESC LIMIT ?)", (KEEP,))
        return w

    def exists(self, w: str) -> bool:
        with self.transaction() as db:
            return db.execute("UPDATE workspace SET used = ? WHERE id = ?", (time.time(), w)).rowcount > 0

    def last(self, w: str) -> int:
        return self.one("SELECT COALESCE(MAX(seq), 0) AS n FROM delivery WHERE workspace = ?", w)["n"]

    def deliver(self, w: str, raw: dict | str, received: str = "") -> str | None:
        """Files one message. Returns the reason when it cannot be read; it is then kept apart."""
        with self.transaction() as db:
            count = db.execute("SELECT (SELECT COUNT(*) FROM delivery WHERE workspace = ?1) + "
                               "(SELECT COUNT(*) FROM refused WHERE workspace = ?1)", (w,)).fetchone()[0]
            if count >= MAX_DELIVERIES:
                raise Full(LIMITS)
            try:
                m = parse(raw)
            except Bad as e:
                text = raw if isinstance(raw, str) else json.dumps(raw)
                db.execute("INSERT INTO refused VALUES (?, ?, ?, ?)", (w, text[:300], str(e), received))
                return str(e)
            body = json.dumps(m.body, separators=(",", ":"))
            size, spots = db.execute("SELECT COALESCE(SUM(LENGTH(body)), 0), COALESCE(SUM(json_array_length(body, '$.spots')), 0) "
                                     "FROM message WHERE workspace = ?", (w,)).fetchone()
            if size + len(body) > MAX_BYTES or spots + (len(m.body["spots"]) if m.kind == "log" else 0) > MAX_SPOTS:
                raise Full(LIMITS)
            db.execute("INSERT INTO message (workspace, kind, key, revision, station, hash, body) VALUES (?, ?, ?, ?, ?, ?, ?) "
                       "ON CONFLICT (workspace, hash) DO NOTHING", (w, m.kind, m.key, m.revision, m.station, m.hash, body))
            db.execute("INSERT INTO delivery SELECT ?1, (SELECT COALESCE(MAX(seq), 0) + 1 FROM delivery WHERE workspace = ?1), id, ?2 "
                       "FROM message WHERE workspace = ?1 AND hash = ?3", (w, received, m.hash))
        return None

    def winners(self, w: str, upto: int | None = None, rule: str = "revision") -> tuple[list[dict], list[dict]]:
        with self.lock:
            rows = self.db.execute(WINNERS, {"workspace": w, "upto": 10**9 if upto is None else upto, "rule": rule}).fetchall()
        found = [{**dict(r), "body": json.loads(r["body"])} for r in rows]
        return [m for m in found if m["role"] == "speaks"], [m for m in found if m["role"] == "conflict"]


class _Transaction:
    """One writer at a time; a call inside another joins it."""

    def __init__(self, store: Store):
        self.store = store

    def __enter__(self) -> sqlite3.Connection:
        self.store.lock.acquire()
        self.outer = not self.store.db.in_transaction
        if self.outer:
            self.store.db.execute("BEGIN IMMEDIATE")
        return self.store.db

    def __exit__(self, kind, *_):
        try:
            if self.outer:
                self.store.db.execute("ROLLBACK" if kind else "COMMIT")
        finally:
            self.store.lock.release()
