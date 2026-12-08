"""SQLite state. Every write that changes money or job status goes through one method here."""

import json
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE workspaces(id TEXT PRIMARY KEY, name TEXT, budget_cents INT, spent_cents INT DEFAULT 0);
CREATE TABLE tokens(token TEXT PRIMARY KEY, ws TEXT, role TEXT, label TEXT);
CREATE TABLE plans(id TEXT PRIMARY KEY, ws TEXT, scene TEXT, source TEXT, tier TEXT, status TEXT,
  notes TEXT, ts REAL);
CREATE TABLE shots(id TEXT PRIMARY KEY, plan_id TEXT, ws TEXT, idx INT, size TEXT, camera TEXT,
  seconds INT, description TEXT, kind TEXT);
CREATE TABLE shot_revs(n INTEGER PRIMARY KEY AUTOINCREMENT, shot_id TEXT, body TEXT);
CREATE TABLE jobs(id TEXT PRIMARY KEY, ws TEXT, shot_id TEXT, status TEXT, provider TEXT,
  degraded INT DEFAULT 0, attempts INT DEFAULT 0, retries INT DEFAULT 0, cost_cents INT DEFAULT 0,
  fast INT DEFAULT 0, idem TEXT, error TEXT, ts REAL, finished REAL, output_id TEXT,
  UNIQUE(ws, idem));
CREATE TABLE outputs(id TEXT PRIMARY KEY, job_id TEXT, version INT, provider TEXT, svg TEXT,
  cost_cents INT, latency_ms INT, degraded INT, ts REAL);
CREATE TABLE events(n INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, job_id TEXT, ts REAL, kind TEXT,
  msg TEXT);
CREATE TABLE audit(n INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, ts REAL, actor TEXT, action TEXT,
  target TEXT, detail TEXT, ai INT);
CREATE TABLE attempts(n INTEGER PRIMARY KEY AUTOINCREMENT, ws TEXT, job_id TEXT, provider TEXT,
  ok INT, latency_ms INT, error TEXT, ts REAL);
"""


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.RLock()
        self.db.executescript(SCHEMA)
        self._seq: dict[str, int] = {}

    def next_id(self, prefix: str) -> str:
        self._seq[prefix] = self._seq.get(prefix, 0) + 1
        return f"{prefix}-{self._seq[prefix]:04d}"

    def q(self, sql: str, args: tuple = ()) -> list[dict]:
        with self.lock:
            return [dict(r) for r in self.db.execute(sql, args).fetchall()]

    def one(self, sql: str, args: tuple = ()) -> dict | None:
        rows = self.q(sql, args)
        return rows[0] if rows else None

    def x(self, sql: str, args: tuple = ()) -> int:
        with self.lock:
            cur = self.db.execute(sql, args)
            self.db.commit()
            return cur.rowcount

    def audit(self, ws: str, actor: str, action: str, target: str, detail: str = "", ai: bool = False) -> None:
        self.x(
            "INSERT INTO audit(ws,ts,actor,action,target,detail,ai) VALUES(?,?,?,?,?,?,?)",
            (ws, time.time(), actor, action, target, detail, int(ai)),
        )

    def event(self, ws: str, job_id: str, kind: str, msg: str) -> dict:
        ts = time.time()
        self.x("INSERT INTO events(ws,job_id,ts,kind,msg) VALUES(?,?,?,?,?)", (ws, job_id, ts, kind, msg))
        return {"job_id": job_id, "ts": ts, "kind": kind, "msg": msg}

    def settle(self, job_id: str, out: dict) -> bool:
        """Mark a job succeeded and charge its workspace in one transaction; a job is charged
        once per output version, so a replayed completion cannot bill twice."""
        with self.lock:
            if self.one("SELECT 1 AS x FROM outputs WHERE id=?", (out["id"],)):
                return False
            job = self.one("SELECT * FROM jobs WHERE id=?", (job_id,))
            if not job or job["status"] == "cancelled":
                return False
            self.db.execute(
                "INSERT INTO outputs(id,job_id,version,provider,svg,cost_cents,latency_ms,degraded,ts)"
                " VALUES(?,?,?,?,?,?,?,?,?)",
                (
                    out["id"],
                    job_id,
                    out["version"],
                    out["provider"],
                    out["svg"],
                    out["cost_cents"],
                    out["latency_ms"],
                    int(out["degraded"]),
                    time.time(),
                ),
            )
            self.db.execute(
                "UPDATE jobs SET status='succeeded', provider=?, degraded=?, cost_cents=cost_cents+?,"
                " output_id=?, error=NULL, finished=? WHERE id=?",
                (out["provider"], int(out["degraded"]), out["cost_cents"], out["id"], time.time(), job_id),
            )
            self.db.execute(
                "UPDATE workspaces SET spent_cents=spent_cents+? WHERE id=?", (out["cost_cents"], job["ws"])
            )
            self.db.commit()
            return True

    def dumps(self, o) -> str:
        return json.dumps(o, separators=(",", ":"))
