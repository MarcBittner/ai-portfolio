"""Append-only, hash-chained audit log in SQLite.

Only the newest ``MAX_ROWS`` events are kept: ``cut`` holds the hash of the last one dropped, and the
chain is checked from there.
"""
import hashlib
import json
import sqlite3
import threading
import time

GENESIS = "0" * 64
MAX_ROWS = 5000
MAX_LISTED = 200

SCHEMA = """
CREATE TABLE IF NOT EXISTS events(
  seq INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT NOT NULL, ts REAL NOT NULL,
  kind TEXT NOT NULL, category TEXT, control TEXT, detail TEXT NOT NULL,
  prev TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs(
  run_id TEXT PRIMARY KEY, ts REAL NOT NULL, suite TEXT NOT NULL, model TEXT NOT NULL,
  status TEXT NOT NULL, summary TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
  BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
CREATE TABLE IF NOT EXISTS cut(seq INTEGER NOT NULL, hash TEXT NOT NULL);
DROP TRIGGER IF EXISTS events_no_delete;
CREATE TRIGGER events_no_delete BEFORE DELETE ON events
  WHEN OLD.seq > (SELECT coalesce(max(seq), 0) FROM cut)
  BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
"""


def digest(prev, run_id, ts, kind, category, control, detail) -> str:
    body = json.dumps([prev, run_id, ts, kind, category, control, detail], sort_keys=True)
    return hashlib.sha256(body.encode()).hexdigest()


class Audit:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def append(self, run_id, kind, category=None, control=None, detail=None) -> dict:
        detail_s = json.dumps(detail or {}, sort_keys=True)
        ts = round(time.time(), 3)
        with self.lock:
            row = self.db.execute("SELECT hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
            prev = row["hash"] if row else GENESIS
            h = digest(prev, run_id, ts, kind, category, control, detail_s)
            cur = self.db.execute(
                "INSERT INTO events(run_id,ts,kind,category,control,detail,prev,hash) VALUES(?,?,?,?,?,?,?,?)",
                (run_id, ts, kind, category, control, detail_s, prev, h))
            self._cut(cur.lastrowid - MAX_ROWS)
            self.db.commit()
        return {"seq": cur.lastrowid, "run_id": run_id, "ts": ts, "kind": kind, "category": category,
                "control": control, "detail": detail or {}, "prev": prev, "hash": h}

    def _cut(self, last: int) -> None:
        row = self.db.execute("SELECT hash FROM events WHERE seq=?", (last,)).fetchone()
        if row:
            self.db.execute("DELETE FROM cut")
            self.db.execute("INSERT INTO cut VALUES(?,?)", (last, row["hash"]))
            self.db.execute("DELETE FROM events WHERE seq<=?", (last,))

    def head(self) -> dict:
        with self.lock:
            n, last = self.db.execute("SELECT count(*), coalesce(max(seq), 0) FROM events").fetchone()
        return {"length": n, "last_seq": last}

    def rows(self, run_id: str | None = None) -> list[dict]:
        q = "SELECT * FROM events" + (" WHERE run_id=?" if run_id else "") + " ORDER BY seq"
        out = []
        for r in self.db.execute(q, (run_id,) if run_id else ()):
            d = dict(r)
            d["detail"] = json.loads(d["detail"])
            out.append(d)
        return out

    def finish_run(self, run_id, suite, model, status, summary: dict) -> None:
        with self.lock:
            self.db.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,?,?,?)",
                            (run_id, round(time.time(), 3), suite, model, status, json.dumps(summary)))
            self.db.execute("DELETE FROM runs WHERE run_id NOT IN (SELECT run_id FROM events)")
            self.db.commit()

    def runs(self, suite: str | None = None) -> list[dict]:
        q = "SELECT * FROM runs" + (" WHERE suite=?" if suite else "") + " ORDER BY ts DESC" + f" LIMIT {MAX_LISTED}"
        out = []
        for r in self.db.execute(q, (suite,) if suite else ()):
            d = dict(r)
            d["summary"] = json.loads(d["summary"])
            out.append(d)
        return out

    def get_run(self, run_id: str) -> dict | None:
        r = self.db.execute("SELECT * FROM runs WHERE run_id=?", (run_id,)).fetchone()
        if not r:
            return None
        d = dict(r)
        d["summary"] = json.loads(d["summary"])
        return d

    def _chain(self) -> tuple[list[dict], str]:
        with self.lock:
            cut = self.db.execute("SELECT hash FROM cut").fetchone()
            return self.rows(), cut["hash"] if cut else GENESIS

    def verify(self) -> dict:
        return self._check(*self._chain())

    @staticmethod
    def _check(rows: list[dict], prev: str) -> dict:
        for r in rows:
            expect = digest(prev, r["run_id"], r["ts"], r["kind"], r["category"], r["control"],
                            json.dumps(r["detail"], sort_keys=True))
            if r["prev"] != prev or r["hash"] != expect:
                return {"ok": False, "checked": r["seq"], "first_broken": r["seq"], "length": len(rows)}
            prev = r["hash"]
        return {"ok": True, "checked": len(rows), "first_broken": None, "length": len(rows),
                "head": prev}

    def tamper_demo(self, seq: int) -> dict:
        """Verify an in-memory copy with one record edited: the chain must break at that record."""
        rows, start = self._chain()
        for r in rows:
            if r["seq"] == seq:
                r["detail"] = {**r["detail"], "edited": True}
        return self._check(rows, start)

    def try_edit(self, seq: int) -> str:
        try:
            with self.lock:
                self.db.execute("UPDATE events SET detail='{}' WHERE seq=?", (seq,))
                self.db.commit()
            return "edit accepted"
        except sqlite3.DatabaseError as e:
            return f"rejected by the database: {e}"
