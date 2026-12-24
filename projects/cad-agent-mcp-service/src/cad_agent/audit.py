"""Append-only, hash-chained audit log in SQLite.

Each record commits to the previous record's hash, and triggers reject UPDATE and
DELETE, so an edit has to bypass the database and is then caught by ``verify``.
Only the newest ``MAX_ROWS`` records are kept: ``audit_cut`` holds the number and hash
of the last one dropped, and the chain is checked from there.
"""

import hashlib
import json
import os
import sqlite3
import threading
import time

GENESIS = "0" * 64
MAX_ROWS = 2000
MAX_VALUE = 8000
DB_PATH = os.environ.get("AUDIT_DB", ":memory:")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit (
  seq INTEGER PRIMARY KEY, ts REAL NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL,
  outcome TEXT NOT NULL, detail TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit_cut (seq INTEGER NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
  BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
DROP TRIGGER IF EXISTS audit_no_delete;
CREATE TRIGGER audit_no_delete BEFORE DELETE ON audit
  WHEN OLD.seq > (SELECT coalesce(max(seq), 0) FROM audit_cut)
  BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
"""


def digest(prev: str, seq: int, ts: float, actor: str, action: str, outcome: str,
           detail: str) -> str:
    body = json.dumps([prev, seq, ts, actor, action, outcome, detail], separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


class AuditLog:
    def __init__(self, path: str = DB_PATH):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.executescript(_SCHEMA)
        self.lock = threading.Lock()

    def append(self, actor: str, action: str, outcome: str, detail: dict) -> dict:
        action = action[:120]
        detail = {k: v if len(json.dumps(v, default=str)) <= MAX_VALUE else "too long to keep"
                  for k, v in detail.items()}
        text = json.dumps(detail, sort_keys=True, separators=(",", ":"), default=str)
        with self.lock:
            row = self.db.execute("SELECT seq, hash FROM audit ORDER BY seq DESC LIMIT 1").fetchone()
            seq, prev = (row[0] + 1, row[1]) if row else (1, GENESIS)
            ts = round(time.time(), 3)
            h = digest(prev, seq, ts, actor, action, outcome, text)
            self.db.execute("INSERT INTO audit VALUES (?,?,?,?,?,?,?,?)",
                            (seq, ts, actor, action, outcome, text, prev, h))
            self._cut(seq - MAX_ROWS)
            self.db.commit()
        return {"seq": seq, "hash": h}

    def _cut(self, last: int) -> None:
        row = self.db.execute("SELECT hash FROM audit WHERE seq = ?", (last,)).fetchone()
        if row:
            self.db.execute("DELETE FROM audit_cut")
            self.db.execute("INSERT INTO audit_cut VALUES (?, ?)", (last, row[0]))
            self.db.execute("DELETE FROM audit WHERE seq <= ?", (last,))

    def count(self) -> int:
        with self.lock:
            return self.db.execute("SELECT count(*) FROM audit").fetchone()[0]

    def rows(self, limit: int = 100, actor: str | None = None, since: int = 0) -> list[dict]:
        q = "SELECT seq, ts, actor, action, outcome, detail, prev, hash FROM audit WHERE seq > ?"
        args: list = [since]
        if actor:
            q += " AND actor = ?"
            args.append(actor)
        with self.lock:
            cur = self.db.execute(q + " ORDER BY seq DESC LIMIT ?", (*args, limit))
            out = cur.fetchall()
        keys = ("seq", "ts", "actor", "action", "outcome", "detail", "prev", "hash")
        return [{**dict(zip(keys, r, strict=True)), "detail": json.loads(r[5])} for r in out]

    def verify(self) -> dict:
        with self.lock:
            rows = self.db.execute(
                "SELECT seq, ts, actor, action, outcome, detail, prev, hash FROM audit ORDER BY seq"
            ).fetchall()
            cut = self.db.execute("SELECT hash FROM audit_cut").fetchone()
        prev = cut[0] if cut else GENESIS
        for seq, ts, actor, action, outcome, detail, p, h in rows:
            if p != prev or digest(p, seq, ts, actor, action, outcome, detail) != h:
                return {"ok": False, "records": len(rows), "first_bad_seq": seq}
            prev = h
        return {"ok": True, "records": len(rows), "head": prev}

    def raw_rewrite(self, seq: int, detail: str) -> str:
        """Red-team helper: attempt an in-place edit and report what stopped it."""
        try:
            with self.lock:
                self.db.execute("UPDATE audit SET detail=? WHERE seq=?", (detail, seq))
            return "edit-applied"
        except sqlite3.DatabaseError as exc:
            return str(exc)
