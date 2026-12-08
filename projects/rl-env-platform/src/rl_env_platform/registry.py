"""SQLite run registry and job table. One connection, one lock; state is rebuilt on start."""
from __future__ import annotations

import json
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
  id TEXT PRIMARY KEY, idem_key TEXT UNIQUE, domain TEXT, preset TEXT, seed INTEGER,
  domain_version TEXT, trainer_rev TEXT, dataset_id TEXT, config TEXT, result TEXT,
  result_hash TEXT, created REAL, train_seconds REAL);
CREATE TABLE IF NOT EXISTS jobs(
  id TEXT PRIMARY KEY, spec TEXT, state TEXT, attempts INTEGER, run_id TEXT, error TEXT,
  log TEXT, created REAL, started REAL, finished REAL);
"""


class Registry:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        with self.lock:
            self.db.executescript(SCHEMA)

    def _next(self, table: str, prefix: str) -> str:
        n = self.db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] + 1
        return f"{prefix}-{n:04d}"

    def add_run(self, **f) -> str:
        with self.lock:
            rid = self._next("runs", "run")
            self.db.execute(
                "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rid, f["idem_key"], f["domain"], f["preset"], f["seed"], f["domain_version"],
                 f["trainer_rev"], f["dataset_id"], json.dumps(f["config"]),
                 json.dumps(f["result"]), f["result_hash"], time.time(), f["train_seconds"]))
            self.db.commit()
            return rid

    def run_by_key(self, key: str):
        with self.lock:
            r = self.db.execute("SELECT * FROM runs WHERE idem_key=?", (key,)).fetchone()
        return self._run(r) if r else None

    def get_run(self, rid: str):
        with self.lock:
            r = self.db.execute("SELECT * FROM runs WHERE id=?", (rid,)).fetchone()
        return self._run(r) if r else None

    def list_runs(self):
        with self.lock:
            rows = self.db.execute("SELECT * FROM runs ORDER BY id").fetchall()
        return [self._run(r, brief=True) for r in rows]

    @staticmethod
    def _run(r, brief=False):
        d = dict(r)
        d["config"] = json.loads(d["config"])
        res = json.loads(d.pop("result"))
        d["overall"], d["slices"] = res["overall"], res["slices"]
        if brief:
            return d
        d["learning_curve"], d["failures"] = res["learning_curve"], res["failures"]
        d["states_learned"] = res["states_learned"]
        return d

    def add_job(self, spec: dict) -> str:
        with self.lock:
            jid = self._next("jobs", "job")
            self.db.execute("INSERT INTO jobs VALUES(?,?,?,?,?,?,?,?,?,?)",
                            (jid, json.dumps(spec), "queued", 0, None, None, "[]", time.time(),
                             None, None))
            self.db.commit()
            return jid

    def update_job(self, jid: str, **f):
        with self.lock:
            for k, v in f.items():
                self.db.execute(f"UPDATE jobs SET {k}=? WHERE id=?", (v, jid))
            self.db.commit()

    def log(self, jid: str, line: str):
        with self.lock:
            cur = json.loads(self.db.execute("SELECT log FROM jobs WHERE id=?", (jid,)).fetchone()[0])
            cur.append(f"{time.strftime('%H:%M:%S')} {line}")
            self.db.execute("UPDATE jobs SET log=? WHERE id=?", (json.dumps(cur), jid))
            self.db.commit()

    def get_job(self, jid: str):
        with self.lock:
            r = self.db.execute("SELECT * FROM jobs WHERE id=?", (jid,)).fetchone()
        return self._job(r) if r else None

    def list_jobs(self):
        with self.lock:
            rows = self.db.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
        return [self._job(r) for r in rows]

    @staticmethod
    def _job(r):
        d = dict(r)
        d["spec"], d["log"] = json.loads(d["spec"]), json.loads(d["log"])
        d["seconds"] = round(d["finished"] - d["started"], 3) if d["finished"] and d["started"] else None
        return d
