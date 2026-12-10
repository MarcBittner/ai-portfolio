"""SQLite data model: transcripts own lines and items; every query is scoped by a hashed workspace key."""
from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
import threading

SCHEMA = """
CREATE TABLE IF NOT EXISTS transcripts(id TEXT PRIMARY KEY, workspace TEXT NOT NULL, content_hash TEXT NOT NULL, title TEXT NOT NULL,
  redacted INTEGER NOT NULL, people_masked INTEGER NOT NULL, source TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP, UNIQUE(workspace, content_hash));
CREATE TABLE IF NOT EXISTS lines(transcript_id TEXT NOT NULL REFERENCES transcripts(id) ON DELETE CASCADE, n INTEGER NOT NULL, ts TEXT, speaker TEXT, text TEXT NOT NULL, PRIMARY KEY(transcript_id, n));
CREATE TABLE IF NOT EXISTS items(id INTEGER PRIMARY KEY AUTOINCREMENT, transcript_id TEXT NOT NULL REFERENCES transcripts(id) ON DELETE CASCADE, kind TEXT NOT NULL CHECK(kind IN ('decision','action')),
  line INTEGER NOT NULL, text TEXT NOT NULL, owner TEXT, due TEXT, found_by TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'open' CHECK(status IN ('open','done')));
CREATE INDEX IF NOT EXISTS items_by_transcript ON items(transcript_id);
"""
MAX_TRANSCRIPTS = 300


def _ws(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


class Store:
    def __init__(self, path: str | None = None) -> None:
        self.db = sqlite3.connect(path or os.environ.get("DB_PATH", ":memory:"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def find(self, key: str, content_hash: str) -> str | None:
        with self.lock:
            row = self.db.execute("SELECT id FROM transcripts WHERE workspace=? AND content_hash=?", (_ws(key), content_hash)).fetchone()
        return row["id"] if row else None

    def save(self, key: str, content_hash: str, title: str, redacted: bool, masked: int, source: str, lines: list, items: list) -> str:
        tid = "tr_" + secrets.token_urlsafe(9)
        with self.lock, self.db:
            cur = self.db.execute("INSERT OR IGNORE INTO transcripts(id,workspace,content_hash,title,redacted,people_masked,source) VALUES(?,?,?,?,?,?,?)",
                                  (tid, _ws(key), content_hash, title, int(redacted), masked, source))
            if not cur.rowcount:
                return self.db.execute("SELECT id FROM transcripts WHERE workspace=? AND content_hash=?", (_ws(key), content_hash)).fetchone()["id"]
            self.db.executemany("INSERT INTO lines VALUES(?,?,?,?,?)", [(tid, x.n, x.ts, x.speaker, x.text) for x in lines])
            self.db.executemany("INSERT INTO items(transcript_id,kind,line,text,owner,due,found_by) VALUES(?,?,?,?,?,?,?)",
                                [(tid, i.kind, i.line, i.text, i.owner, i.due, i.found_by) for i in items])
            self.db.execute("DELETE FROM transcripts WHERE id IN (SELECT id FROM transcripts ORDER BY rowid DESC LIMIT -1 OFFSET ?)", (MAX_TRANSCRIPTS,))
        return tid

    def get(self, key: str, tid: str) -> dict | None:
        with self.lock:
            t = self.db.execute("SELECT id,title,redacted,people_masked,source,created FROM transcripts WHERE id=? AND workspace=?", (tid, _ws(key))).fetchone()
            if not t:
                return None
            lines = [dict(r) for r in self.db.execute("SELECT n,ts,speaker,text FROM lines WHERE transcript_id=? ORDER BY n", (tid,))]
            items = [dict(r) for r in self.db.execute("SELECT id,kind,line,text,owner,due,found_by,status FROM items WHERE transcript_id=? ORDER BY line,kind", (tid,))]
        return {**dict(t), "redacted": bool(t["redacted"]), "lines": lines,
                "decisions": [i for i in items if i["kind"] == "decision"], "action_items": [i for i in items if i["kind"] == "action"]}

    def actions(self, key: str, owner: str | None, status: str | None) -> list[dict]:
        sql = "SELECT i.id,i.text,i.owner,i.due,i.status,i.line,t.id AS transcript_id,t.title FROM items i JOIN transcripts t ON t.id=i.transcript_id WHERE t.workspace=? AND i.kind='action'"
        args: list = [_ws(key)]
        for col, val in (("i.owner", owner), ("i.status", status)):
            if val:
                sql += f" AND {col}=?"
                args.append(val)
        with self.lock:
            return [dict(r) for r in self.db.execute(sql + " ORDER BY i.id LIMIT 200", args)]

    def set_status(self, key: str, item_id: int, status: str) -> bool:
        with self.lock, self.db:
            return bool(self.db.execute("UPDATE items SET status=? WHERE id=? AND transcript_id IN (SELECT id FROM transcripts WHERE workspace=?)", (status, item_id, _ws(key))).rowcount)
