"""Workspaces in SQLite. The file is thrown away at every start: the visitor's browser can hand its own copy back."""
import json
import secrets
import sqlite3
import tempfile
import threading
import time
from contextlib import contextmanager
from pathlib import Path

MAX_WORKSPACES = 300
MAX_HISTORY = 30
FIELDS = ["id", "name", "key", "kind", "date", "source", "anchor", "days", "direction", "mail", "trigger", "done", "off"]
SCHEMA = """
create table workspaces (id text primary key, version integer not null, today text not null, touched real not null);
create table deadlines (
  workspace_id text not null references workspaces(id) on delete cascade, position integer not null, id text not null,
  name text not null, key text not null, kind text not null check (kind in ('order', 'rule', 'service', 'agreed')), date text,
  source text not null, anchor text not null, days integer, direction text not null, mail integer not null, trigger text,
  done integer not null, off integer not null, primary key (workspace_id, id));
create table changes (
  workspace_id text not null references workspaces(id) on delete cascade, seq integer not null, version integer not null,
  title text not null, lines text not null, before text, primary key (workspace_id, seq));
"""


class Gone(Exception):
    pass


class Conflict(Exception):
    pass


class Store:
    def __init__(self, path: Path | None = None):
        self.path = path or Path(tempfile.gettempdir()) / "docketupdate.sqlite"
        for suffix in ("", "-journal", "-wal", "-shm"):
            Path(f"{self.path}{suffix}").unlink(missing_ok=True)
        self.lock = threading.Lock()
        with self._tx() as db:
            for statement in SCHEMA.split(";"):
                db.execute(statement)

    @contextmanager
    def _tx(self):
        with self.lock:
            db = sqlite3.connect(self.path, isolation_level=None)
            db.row_factory = sqlite3.Row
            try:
                db.execute("pragma foreign_keys = on")
                db.execute("begin immediate")
                yield db
                db.execute("commit")
            except BaseException:
                if db.in_transaction:
                    db.execute("rollback")
                raise
            finally:
                db.close()

    def create(self, today: str, entries: list[dict], *, wid: str = "", version: int = 1, history: list[dict] = (), undo=None) -> dict:
        wid = wid or secrets.token_hex(16)
        with self._tx() as db:
            if not db.execute("select 1 from workspaces where id = ?", (wid,)).fetchone():
                db.execute("insert into workspaces values (?, ?, ?, ?)", (wid, version, today, time.time()))
                self._write(db, wid, entries)
                for n, h in enumerate(reversed(history)):
                    last = n == len(history) - 1
                    db.execute("insert into changes values (?, ?, ?, ?, ?, ?)",
                               (wid, n + 1, version if last else 0, h["title"], json.dumps(h["lines"]), json.dumps(undo) if last and undo else None))
                db.execute("delete from workspaces where id in (select id from workspaces order by touched desc limit -1 offset ?)",
                           (MAX_WORKSPACES,))
            return self._state(db, wid)

    def get(self, wid: str) -> dict:
        with self._tx() as db:
            return self._state(db, wid)

    def change(self, wid: str, version: int, edit) -> dict:
        """Runs `edit(state)` and saves what it returns, only if nobody changed the docket since `version`."""
        with self._tx() as db:
            state = self._state(db, wid)
            if state["version"] != version:
                raise Conflict
            new = edit(state)
            db.execute("update workspaces set version = version + 1, today = ?, touched = ? where id = ?",
                       (new.get("today", state["today"]), time.time(), wid))
            if "entries" in new:
                self._write(db, wid, new["entries"])
            if "title" in new:
                seq = db.execute("select coalesce(max(seq), 0) + 1 from changes where workspace_id = ?", (wid,)).fetchone()[0]
                before = json.dumps(state["entries"]) if new.get("undoable") else None
                db.execute("insert into changes values (?, ?, ?, ?, ?, ?)", (wid, seq, version + 1, new["title"], json.dumps(new["lines"]), before))
                db.execute("delete from changes where workspace_id = ? and seq <= ?", (wid, seq - MAX_HISTORY))
            return self._state(db, wid)

    def _write(self, db, wid: str, entries: list[dict]):
        db.execute("delete from deadlines where workspace_id = ?", (wid,))
        db.executemany(f"insert into deadlines (workspace_id, position, {', '.join(FIELDS)}) values (?, ?{', ?' * len(FIELDS)})",
                       [(wid, i, *(e[f] for f in FIELDS)) for i, e in enumerate(entries)])

    def _state(self, db, wid: str) -> dict:
        w = db.execute("select * from workspaces where id = ?", (wid,)).fetchone()
        if not w:
            raise Gone
        rows = db.execute(f"select {', '.join(FIELDS)} from deadlines where workspace_id = ? order by date is null, date, position", (wid,))
        entries = [dict(r) | {"mail": bool(r["mail"]), "done": bool(r["done"]), "off": bool(r["off"])} for r in rows]
        log = db.execute("select * from changes where workspace_id = ? order by seq desc", (wid,)).fetchall()
        # Undo only while the approval is the last thing that happened, so it never throws away later work.
        undo = json.loads(log[0]["before"]) if log and log[0]["before"] and log[0]["version"] == w["version"] else None
        return {"id": wid, "version": w["version"], "today": w["today"], "entries": entries,
                "history": [{"title": r["title"], "lines": json.loads(r["lines"])} for r in log], "undo": undo}
