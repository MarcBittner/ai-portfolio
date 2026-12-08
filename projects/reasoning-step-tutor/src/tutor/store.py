"""SQLite with versioned migrations, an append-only event log, and replayable consumers."""
from __future__ import annotations

import json
import sqlite3
import threading
import time

MIGRATIONS = [
    """CREATE TABLE events (off INTEGER PRIMARY KEY AUTOINCREMENT, topic TEXT NOT NULL,
         learner TEXT NOT NULL, payload TEXT NOT NULL, ts REAL NOT NULL);
       CREATE TABLE consumers (name TEXT PRIMARY KEY, next_off INTEGER NOT NULL DEFAULT 1);""",
    """CREATE TABLE mastery (learner TEXT NOT NULL, skill TEXT NOT NULL, score REAL NOT NULL,
         PRIMARY KEY (learner, skill));
       CREATE TABLE board (learner TEXT NOT NULL, misconception TEXT NOT NULL, n INTEGER NOT NULL,
         PRIMARY KEY (learner, misconception));""",
    "ALTER TABLE board ADD COLUMN solved INTEGER NOT NULL DEFAULT 0;",
]
START = 0.5


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.lock = threading.RLock()
        self.version = 0
        self.migrate()

    def migrate(self) -> None:
        with self.lock:
            self.db.execute("CREATE TABLE IF NOT EXISTS schema_version (v INTEGER NOT NULL)")
            row = self.db.execute("SELECT MAX(v) FROM schema_version").fetchone()
            cur = row[0] or 0
            for i, sql in enumerate(MIGRATIONS[cur:], cur + 1):
                self.db.executescript(sql)
                self.db.execute("INSERT INTO schema_version VALUES (?)", (i,))
            self.db.commit()
            self.version = self.db.execute("SELECT MAX(v) FROM schema_version").fetchone()[0]

    def publish(self, topic: str, learner: str, payload: dict) -> int:
        with self.lock:
            cur = self.db.execute("INSERT INTO events (topic, learner, payload, ts) VALUES (?,?,?,?)",
                                  (topic, learner, json.dumps(payload), time.time()))
            self.db.commit()
            return cur.lastrowid

    def head(self) -> int:
        with self.lock:
            return self.db.execute("SELECT COALESCE(MAX(off),0) FROM events").fetchone()[0]

    def offsets(self) -> dict:
        with self.lock:
            rows = self.db.execute("SELECT name, next_off FROM consumers").fetchall()
        head = self.head()
        return {"head": head, "consumers": {n: {"next": o, "lag": max(0, head - (o - 1))} for n, o in rows}}

    def drain(self) -> int:
        """Run every consumer to the head. Handlers are applied once per offset."""
        done = 0
        with self.lock:
            for name, handler in (("mastery", self._mastery), ("board", self._board)):
                self.db.execute("INSERT OR IGNORE INTO consumers (name) VALUES (?)", (name,))
                nxt = self.db.execute("SELECT next_off FROM consumers WHERE name=?", (name,)).fetchone()[0]
                rows = self.db.execute("SELECT off, learner, payload FROM events WHERE off>=? ORDER BY off", (nxt,)).fetchall()
                for off, learner, payload in rows:
                    handler(learner, json.loads(payload))
                    self.db.execute("UPDATE consumers SET next_off=? WHERE name=?", (off + 1, name))
                    done += 1
            self.db.commit()
        return done

    def rebuild(self) -> dict:
        """Drop both projections and replay the log from offset 1."""
        with self.lock:
            self.db.execute("DELETE FROM mastery")
            self.db.execute("DELETE FROM board")
            self.db.execute("UPDATE consumers SET next_off=1")
            self.db.commit()
            n = self.drain()
        return {"replayed": n}

    def _mastery(self, learner: str, p: dict) -> None:
        for skill, ok in p.get("outcomes", {}).items():
            row = self.db.execute("SELECT score FROM mastery WHERE learner=? AND skill=?", (learner, skill)).fetchone()
            s = row[0] if row else START
            s = s + 0.15 * (1 - s) if ok else s - 0.2 * s
            self.db.execute("INSERT OR REPLACE INTO mastery VALUES (?,?,?)", (learner, skill, round(s, 4)))

    def _board(self, learner: str, p: dict) -> None:
        m = p.get("misconception")
        if m:
            self.db.execute("INSERT OR IGNORE INTO board (learner, misconception, n) VALUES (?,?,0)", (learner, m))
            self.db.execute("UPDATE board SET n=n+1 WHERE learner=? AND misconception=?", (learner, m))
        if p.get("solved"):
            self.db.execute("INSERT OR IGNORE INTO board (learner, misconception, n) VALUES (?,?,0)", (learner, "_solved"))
            self.db.execute("UPDATE board SET solved=solved+1 WHERE learner=? AND misconception=?", (learner, "_solved"))

    def mastery(self, learner: str) -> dict[str, float]:
        with self.lock:
            return dict(self.db.execute("SELECT skill, score FROM mastery WHERE learner=?", (learner,)).fetchall())

    def learners(self) -> list[str]:
        with self.lock:
            return [r[0] for r in self.db.execute("SELECT DISTINCT learner FROM events ORDER BY learner")]

    def misconceptions(self, learner: str) -> dict[str, int]:
        with self.lock:
            rows = self.db.execute("SELECT misconception, n FROM board WHERE learner=? AND misconception!='_solved' AND n>0", (learner,)).fetchall()
        return dict(rows)

    def solved(self, learner: str) -> int:
        with self.lock:
            row = self.db.execute("SELECT solved FROM board WHERE learner=? AND misconception='_solved'", (learner,)).fetchone()
        return row[0] if row else 0

    def attempts(self, learner: str) -> int:
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM events WHERE learner=?", (learner,)).fetchone()[0]
