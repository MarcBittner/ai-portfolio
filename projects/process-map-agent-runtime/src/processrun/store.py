"""Run state in SQLite, shared by the API process and the worker processes."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, case_id TEXT, status TEXT, kill_at TEXT, created REAL,
  finished REAL, restarts INTEGER DEFAULT 0, decision TEXT);
CREATE TABLE IF NOT EXISTS journal(run_id TEXT, step TEXT, output TEXT, worker INTEGER, PRIMARY KEY(run_id, step));
CREATE TABLE IF NOT EXISTS spans(id TEXT PRIMARY KEY, run_id TEXT, step TEXT, worker INTEGER, start REAL, end REAL,
  status TEXT, context TEXT);
CREATE TABLE IF NOT EXISTS effects(key TEXT PRIMARY KEY, run_id TEXT, kind TEXT, detail TEXT);
CREATE TABLE IF NOT EXISTS logs(n INTEGER PRIMARY KEY AUTOINCREMENT, run_id TEXT, line TEXT);
"""


def default_path() -> str:
    return os.environ.get("RUN_DB", "/tmp/processrun.db")


class Store:
    def __init__(self, path: str | None = None):
        self.path = path or default_path()
        self.db = sqlite3.connect(self.path, timeout=30, isolation_level=None, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        # Survives a killed process, which is the failure shown here; skips an fsync per write.
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.executescript(SCHEMA)

    def _all(self, sql: str, *args) -> list[dict]:
        return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def create_run(self, case_id: str, kill_at: str | None) -> str:
        run_id = secrets.token_hex(8)
        self.db.execute("INSERT INTO runs(id, case_id, status, kill_at, created) VALUES(?,?,?,?,?)",
                        (run_id, case_id, "queued", kill_at, time.time()))
        return run_id

    def run(self, run_id: str) -> dict | None:
        rows = self._all("SELECT * FROM runs WHERE id=?", run_id)
        return rows[0] if rows else None

    def set_status(self, run_id: str, status: str, decision: str | None = None) -> None:
        done = time.time() if status in ("completed", "held", "failed") else None
        self.db.execute("UPDATE runs SET status=?, finished=?, decision=COALESCE(?, decision) WHERE id=?",
                        (status, done, decision, run_id))

    def take_kill(self, run_id: str, step: str) -> bool:
        """True once: the replacement worker must not die at the same point."""
        cur = self.db.execute("UPDATE runs SET kill_at=NULL WHERE id=? AND kill_at=?", (run_id, step))
        return cur.rowcount == 1

    def journal(self, run_id: str) -> dict[str, dict]:
        return {r["step"]: json.loads(r["output"]) for r in
                self._all("SELECT step, output FROM journal WHERE run_id=?", run_id)}

    def commit(self, run_id: str, step: str, output: dict, worker: int) -> None:
        self.db.execute("INSERT OR IGNORE INTO journal VALUES(?,?,?,?)", (run_id, step, json.dumps(output), worker))

    def start_span(self, run_id: str, step: str, worker: int, context: dict, status: str = "running") -> str:
        span_id = secrets.token_hex(8)
        now = time.time()
        end = now if status == "replayed" else None
        self.db.execute("INSERT INTO spans VALUES(?,?,?,?,?,?,?,?)",
                        (span_id, run_id, step, worker, now, end, status, json.dumps(context)))
        return span_id

    def end_span(self, span_id: str, status: str = "ok") -> None:
        self.db.execute("UPDATE spans SET end=?, status=? WHERE id=?", (time.time(), status, span_id))

    def worker_lost(self, run_id: str, worker: int) -> None:
        self.db.execute("UPDATE spans SET end=?, status='lost' WHERE run_id=? AND worker=? AND status='running'",
                        (time.time(), run_id, worker))
        self.db.execute("UPDATE runs SET restarts=restarts+1 WHERE id=?", (run_id,))

    def spans(self, run_id: str) -> list[dict]:
        rows = self._all("SELECT * FROM spans WHERE run_id=? ORDER BY start", run_id)
        for r in rows:
            r["context"] = json.loads(r["context"])
        return rows

    def write_once(self, key: str, run_id: str, kind: str, detail: dict) -> bool:
        cur = self.db.execute("INSERT OR IGNORE INTO effects VALUES(?,?,?,?)", (key, run_id, kind, json.dumps(detail)))
        return cur.rowcount == 1

    def effects(self, run_id: str) -> list[dict]:
        rows = self._all("SELECT key, kind, detail FROM effects WHERE run_id=? ORDER BY kind", run_id)
        for r in rows:
            r["detail"] = json.loads(r["detail"])
        return rows

    def log(self, run_id: str, msg: str, level: str = "info", **fields) -> None:
        line = json.dumps({"ts": round(time.time(), 3), "level": level, "trace_id": run_id, "msg": msg, **fields})
        self.db.execute("INSERT INTO logs(run_id, line) VALUES(?,?)", (run_id, line))
        print(line, flush=True)

    def logs(self, run_id: str) -> list[dict]:
        return [json.loads(r["line"]) for r in self._all("SELECT line FROM logs WHERE run_id=? ORDER BY n", run_id)]

    def prune(self, keep: int = 200) -> None:
        old = "SELECT id FROM runs ORDER BY created DESC LIMIT -1 OFFSET ?"
        for table in ("journal", "spans", "effects", "logs"):
            self.db.execute(f"DELETE FROM {table} WHERE run_id IN ({old})", (keep,))  # noqa: S608 - fixed names
        self.db.execute(f"DELETE FROM runs WHERE id IN ({old})", (keep,))  # noqa: S608
