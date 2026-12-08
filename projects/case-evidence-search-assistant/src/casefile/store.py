"""SQLite review queue and a hash-chained audit log (each row commits to the previous one)."""

import hashlib
import json
import os
import sqlite3
import threading
import time

MAX_QUEUE = 200
GENESIS = "0" * 64


class Store:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or os.environ.get("CASEFILE_DB", "/tmp/casefile.db")
        self.lock = threading.Lock()
        with self._db() as db:
            db.executescript(
                "CREATE TABLE IF NOT EXISTS queue(id INTEGER PRIMARY KEY, question TEXT, "
                "status TEXT, resolution TEXT, created REAL);"
                "CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY, ts REAL, actor TEXT, "
                "action TEXT, detail TEXT, prev TEXT, hash TEXT);"
            )

    def _db(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def audit(self, actor: str, action: str, detail: dict) -> dict:
        with self.lock, self._db() as db:
            row = db.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
            prev = row["hash"] if row else GENESIS
            ts = round(time.time(), 3)
            body = json.dumps(detail, sort_keys=True)
            h = hashlib.sha256(f"{prev}|{ts}|{actor}|{action}|{body}".encode()).hexdigest()
            cur = db.execute(
                "INSERT INTO audit(ts,actor,action,detail,prev,hash) VALUES(?,?,?,?,?,?)",
                (ts, actor, action, body, prev, h))
            return {"id": cur.lastrowid, "hash": h}

    def audit_log(self, limit: int = 200) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]

    def verify_chain(self) -> dict:
        with self._db() as db:
            rows = db.execute("SELECT * FROM audit ORDER BY id").fetchall()
        prev = GENESIS
        for r in rows:
            h = hashlib.sha256(
                f"{prev}|{r['ts']}|{r['actor']}|{r['action']}|{r['detail']}".encode()).hexdigest()
            if r["prev"] != prev or r["hash"] != h:
                return {"ok": False, "entries": len(rows), "broken_at": r["id"]}
            prev = h
        return {"ok": True, "entries": len(rows), "broken_at": None}

    def enqueue(self, question: str) -> int | None:
        with self._db() as db:
            if db.execute("SELECT COUNT(*) FROM queue").fetchone()[0] >= MAX_QUEUE:
                return None
            dup = db.execute("SELECT id FROM queue WHERE question=? AND status='open'",
                             (question,)).fetchone()
            if dup:
                return dup["id"]
            cur = db.execute("INSERT INTO queue(question,status,created) VALUES(?,?,?)",
                             (question, "open", time.time()))
            qid = cur.lastrowid
        self.audit("system", "queue.opened", {"queue_id": qid, "question": question})
        return qid

    def queue(self) -> list[dict]:
        with self._db() as db:
            rows = db.execute("SELECT * FROM queue ORDER BY id DESC").fetchall()
        return [{**dict(r), "resolution": json.loads(r["resolution"]) if r["resolution"] else None}
                for r in rows]

    def get(self, qid: int) -> dict | None:
        return next((q for q in self.queue() if q["id"] == qid), None)

    def close(self, qid: int, status: str, resolution: dict, reviewer: str) -> bool:
        with self._db() as db:
            cur = db.execute("UPDATE queue SET status=?, resolution=? WHERE id=? AND status='open'",
                             (status, json.dumps(resolution, sort_keys=True), qid))
            changed = cur.rowcount == 1
        if changed:
            self.audit(reviewer, f"queue.{status}", {"queue_id": qid, **resolution})
        return changed
