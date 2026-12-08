"""SQLite: cases, reviewer overrides and an append-only audit log. In-memory unless SUITRESPONSE_DB is set."""

import json
import os
import sqlite3
import threading
import time

SCHEMA = """
create table if not exists cases(id integer primary key, text text, as_of text, assist text, narration text, created real);
create table if not exists overrides(id integer primary key, case_id int, field text, old text, new text, reason text, actor text, ts real);
create table if not exists audit(id integer primary key, ts real, actor text, action text, case_id int, detail text);
"""


class Store:
    def __init__(self, path: str | None = None):
        self.db = sqlite3.connect(path or os.environ.get("SUITRESPONSE_DB", ":memory:"), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def audit(self, actor: str, action: str, case_id: int | None, detail: dict | str = "") -> None:
        with self.lock:
            self.db.execute(
                "insert into audit(ts, actor, action, case_id, detail) values (?,?,?,?,?)",
                (time.time(), actor, action, case_id, detail if isinstance(detail, str) else json.dumps(detail)),
            )
            self.db.commit()

    def add_case(self, text: str, as_of: str, assist: dict, narration: dict) -> int:
        with self.lock:
            cur = self.db.execute(
                "insert into cases(text, as_of, assist, narration, created) values (?,?,?,?,?)",
                (text, as_of, json.dumps(assist), json.dumps(narration), time.time()),
            )
            self.db.commit()
            return cur.lastrowid

    def case(self, case_id: int) -> dict | None:
        with self.lock:
            r = self.db.execute("select * from cases where id=?", (case_id,)).fetchone()
        if not r:
            return None
        return {"id": r["id"], "text": r["text"], "as_of": r["as_of"], "assist": json.loads(r["assist"]),
                "narration": json.loads(r["narration"])}  # fmt: skip

    def set_narration(self, case_id: int, narration: dict) -> None:
        with self.lock:
            self.db.execute("update cases set narration=? where id=?", (json.dumps(narration), case_id))
            self.db.commit()

    def add_override(self, case_id: int, field: str, old: str | None, new: str, reason: str, actor: str) -> None:
        with self.lock:
            self.db.execute(
                "insert into overrides(case_id, field, old, new, reason, actor, ts) values (?,?,?,?,?,?,?)",
                (case_id, field, old, new, reason, actor, time.time()),
            )
            self.db.commit()

    def overrides(self, case_id: int) -> list[dict]:
        with self.lock:
            rows = self.db.execute("select * from overrides where case_id=? order by id", (case_id,)).fetchall()
        return [dict(r) for r in rows]

    def audit_log(self, case_id: int | None = None) -> list[dict]:
        q, a = (
            ("select * from audit where case_id=? order by id", (case_id,))
            if case_id
            else ("select * from audit order by id", ())
        )
        with self.lock:
            return [dict(r) for r in self.db.execute(q, a).fetchall()]
