"""Run queue, step journal, side effects and spans. SQLite by default, Postgres with DATABASE_URL."""
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager

from .scheduler import pick

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, tenant TEXT, kind TEXT, options TEXT,
       state TEXT, attempts INTEGER, owner TEXT, lease_until DOUBLE PRECISION, result TEXT,
       created DOUBLE PRECISION)""",
    """CREATE TABLE IF NOT EXISTS steps (run_id TEXT, key TEXT, kind TEXT, result TEXT, owner TEXT,
       at DOUBLE PRECISION, PRIMARY KEY (run_id, key))""",
    """CREATE TABLE IF NOT EXISTS effects (idempotency_key TEXT PRIMARY KEY, run_id TEXT, body TEXT,
       at DOUBLE PRECISION)""",
    "CREATE TABLE IF NOT EXISTS events (run_id TEXT, at DOUBLE PRECISION, text TEXT)",
    """CREATE TABLE IF NOT EXISTS spans (run_id TEXT, span_id TEXT, parent_id TEXT, name TEXT,
       start_ns BIGINT, end_ns BIGINT, attributes TEXT)""",
]


class Store:
    def __init__(self, url: str | None = None):
        self.url = url or os.environ.get("DATABASE_URL") or os.environ.get("RUNPLANE_DB", "/tmp/runplane.db")
        self.postgres = self.url.startswith("postgres")
        with self.tx() as q:
            for statement in SCHEMA:
                q(statement)

    @contextmanager
    def tx(self, exclusive: bool = False):
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row
            with psycopg.connect(self.url, row_factory=dict_row) as conn:
                if exclusive:
                    conn.execute("SELECT pg_advisory_xact_lock(7421)")
                yield lambda sql, args=(): conn.execute(sql.replace("?", "%s"), args)
            return
        conn = sqlite3.connect(self.url, timeout=15, isolation_level=None)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("BEGIN IMMEDIATE" if exclusive else "BEGIN")
            yield conn.execute
            conn.execute("COMMIT")
        finally:
            conn.close()

    def rows(self, sql: str, args=()) -> list[dict]:
        with self.tx() as q:
            return [dict(r) for r in q(sql, args).fetchall()]

    def enqueue(self, tenant: str, kind: str, options: dict) -> str:
        run_id = uuid.uuid4().hex[:10]
        with self.tx() as q:
            q("INSERT INTO runs VALUES (?,?,?,?,'queued',0,NULL,0,NULL,?)",
              (run_id, tenant, kind, json.dumps(options), time.time()))
        return run_id

    def claim(self, owner: str, lease: float) -> dict | None:
        """Atomically lease one run. A lapsed lease puts a run back in the queue."""
        now = time.time()
        with self.tx(exclusive=True) as q:
            for dead in q("SELECT id, owner FROM runs WHERE state='running' AND lease_until<?",
                          (now,)).fetchall():
                q("UPDATE runs SET state='queued', owner=NULL WHERE id=?", (dead["id"],))
                q("INSERT INTO events VALUES (?,?,?)",
                  (dead["id"], now, f"lease held by {dead['owner']} expired; run re-queued"))
            queued = [dict(r) for r in
                      q("SELECT * FROM runs WHERE state='queued' ORDER BY created").fetchall()]
            running = {r["tenant"]: r["n"] for r in q(
                "SELECT tenant, COUNT(*) AS n FROM runs WHERE state='running' GROUP BY tenant").fetchall()}
            run = pick(queued, running)
            if run is None:
                return None
            q("UPDATE runs SET state='running', owner=?, lease_until=?, attempts=attempts+1 WHERE id=?",
              (owner, now + lease, run["id"]))
            q("INSERT INTO events VALUES (?,?,?)",
              (run["id"], now, f"leased by {owner} (attempt {run['attempts'] + 1})"))
            run["attempts"] += 1
            return run

    def heartbeat(self, run_id: str, owner: str, lease: float) -> None:
        with self.tx() as q:
            q("UPDATE runs SET lease_until=? WHERE id=? AND owner=?", (time.time() + lease, run_id, owner))

    def finish(self, run_id: str, owner: str, state: str, result: dict) -> None:
        with self.tx() as q:
            q("UPDATE runs SET state=?, result=? WHERE id=? AND owner=?",
              (state, json.dumps(result), run_id, owner))
            q("INSERT INTO events VALUES (?,?,?)", (run_id, time.time(), f"{state} on {owner}"))

    def event(self, run_id: str, text: str) -> None:
        with self.tx() as q:
            q("INSERT INTO events VALUES (?,?,?)", (run_id, time.time(), text))

    def step(self, run_id: str, key: str):
        found = self.rows("SELECT result FROM steps WHERE run_id=? AND key=?", (run_id, key))
        return json.loads(found[0]["result"]) if found else None

    def save_step(self, run_id: str, key: str, kind: str, result, owner: str) -> None:
        with self.tx() as q:
            q("INSERT INTO steps VALUES (?,?,?,?,?,?) ON CONFLICT DO NOTHING",
              (run_id, key, kind, json.dumps(result), owner, time.time()))

    def effect(self, key: str, run_id: str, body: dict) -> bool:
        """Apply a side effect at most once. False means an earlier attempt already did it."""
        with self.tx() as q:
            cur = q("INSERT INTO effects VALUES (?,?,?,?) ON CONFLICT DO NOTHING",
                    (key, run_id, json.dumps(body), time.time()))
            return cur.rowcount == 1

    def run(self, run_id: str) -> dict | None:
        found = self.rows("SELECT * FROM runs WHERE id=?", (run_id,))
        if not found:
            return None
        run = found[0]
        run["options"] = json.loads(run["options"])
        run["result"] = json.loads(run["result"]) if run["result"] else None
        run["events"] = self.rows("SELECT at, text FROM events WHERE run_id=? ORDER BY at", (run_id,))
        run["steps"] = [{**s, "result": json.loads(s["result"])} for s in self.rows(
            "SELECT key, kind, result, owner, at FROM steps WHERE run_id=? ORDER BY at", (run_id,))]
        run["effects"] = [{"key": e["idempotency_key"], **json.loads(e["body"])} for e in self.rows(
            "SELECT idempotency_key, body FROM effects WHERE run_id=?", (run_id,))]
        run["spans"] = [{**s, "attributes": json.loads(s["attributes"])} for s in self.rows(
            "SELECT * FROM spans WHERE run_id=? ORDER BY start_ns", (run_id,))]
        return run
