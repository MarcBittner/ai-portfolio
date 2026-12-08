"""SQLite review queue and hash-chained audit log, scoped by tenant on every query."""

import hashlib
import json
import sqlite3
import threading
import time


class Store:
    def __init__(self, path: str = ":memory:"):
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.lock = threading.Lock()
        self.db.executescript(
            """CREATE TABLE IF NOT EXISTS queue(tenant TEXT, key TEXT, kind TEXT, label TEXT, reason TEXT,
                 status TEXT DEFAULT 'open', value TEXT, doc TEXT, page INTEGER, note TEXT, created REAL,
                 PRIMARY KEY(tenant, key));
               CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT, tenant TEXT, ts REAL,
                 actor TEXT, action TEXT, target TEXT, detail TEXT, prev TEXT, hash TEXT);"""
        )

    def enqueue(self, tenant: str, key: str, kind: str, label: str, reason: str) -> None:
        with self.lock:
            cur = self.db.execute("INSERT OR IGNORE INTO queue(tenant,key,kind,label,reason,created) VALUES(?,?,?,?,?,?)",
                                  (tenant, key, kind, label, reason, time.time()))
            if cur.rowcount:
                self._audit(tenant, "system", "queued", key, {"reason": reason})
            self.db.commit()

    def queue(self, tenant: str) -> list[dict]:
        with self.lock:
            rows = self.db.execute("SELECT * FROM queue WHERE tenant=? ORDER BY created, key", (tenant,)).fetchall()
        return [dict(r) for r in rows]

    def decide(self, tenant: str, key: str, action: str, actor: str, value: str | None, doc: str | None,
               page: int | None, note: str | None) -> dict | None:
        status = {"approve": "approved", "correct": "corrected", "confirm_absent": "confirmed_absent"}[action]
        with self.lock:
            cur = self.db.execute("UPDATE queue SET status=?, value=?, doc=?, page=?, note=? WHERE tenant=? AND key=?",
                                  (status, value, doc, page, note, tenant, key))
            if not cur.rowcount:
                return None
            e = self._audit(tenant, actor, action, key, {"value": value, "doc": doc, "page": page, "note": note})
            self.db.commit()
        return e

    def _audit(self, tenant: str, actor: str, action: str, target: str, detail: dict) -> dict:
        row = self.db.execute("SELECT hash FROM audit WHERE tenant=? ORDER BY id DESC LIMIT 1", (tenant,)).fetchone()
        prev = row["hash"] if row else ""
        ts = round(time.time(), 3)
        body = json.dumps([tenant, ts, actor, action, target, detail], sort_keys=True)
        h = hashlib.sha256((prev + body).encode()).hexdigest()
        self.db.execute("INSERT INTO audit(tenant,ts,actor,action,target,detail,prev,hash) VALUES(?,?,?,?,?,?,?,?)",
                        (tenant, ts, actor, action, target, json.dumps(detail, sort_keys=True), prev, h))
        return {"ts": ts, "actor": actor, "action": action, "target": target, "detail": detail, "hash": h}

    def audit(self, tenant: str) -> dict:
        with self.lock:
            rows = [dict(r) for r in self.db.execute("SELECT * FROM audit WHERE tenant=? ORDER BY id", (tenant,))]
        prev, ok = "", True
        for r in rows:
            body = json.dumps([r["tenant"], r["ts"], r["actor"], r["action"], r["target"], json.loads(r["detail"])],
                              sort_keys=True)
            ok &= r["prev"] == prev and r["hash"] == hashlib.sha256((prev + body).encode()).hexdigest()
            prev = r["hash"]
            r["detail"] = json.loads(r["detail"])
            del r["tenant"], r["id"]
        return {"entries": rows, "chain_ok": bool(ok)}
