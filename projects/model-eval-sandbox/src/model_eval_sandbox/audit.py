"""Append-only, hash-chained audit log in SQLite."""
import hashlib
import json
import sqlite3
import threading
import time

GENESIS = "0" * 64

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
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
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
            self.db.commit()
        return {"seq": cur.lastrowid, "run_id": run_id, "ts": ts, "kind": kind, "category": category,
                "control": control, "detail": detail or {}, "prev": prev, "hash": h}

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
            self.db.commit()

    def runs(self, suite: str | None = None) -> list[dict]:
        q = "SELECT * FROM runs" + (" WHERE suite=?" if suite else "") + " ORDER BY ts DESC"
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

    def verify(self, rows: list[dict] | None = None) -> dict:
        rows = self.rows() if rows is None else rows
        prev = GENESIS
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
        rows = self.rows()
        for r in rows:
            if r["seq"] == seq:
                r["detail"] = {**r["detail"], "edited": True}
        return self.verify(rows)

    def try_edit(self, seq: int) -> str:
        try:
            with self.lock:
                self.db.execute("UPDATE events SET detail='{}' WHERE seq=?", (seq,))
                self.db.commit()
            return "edit accepted"
        except sqlite3.DatabaseError as e:
            return f"rejected by the database: {e}"
