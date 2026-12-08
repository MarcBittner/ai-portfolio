"""SQLite store for human overrides and the audit trail."""

import os
import sqlite3
import threading
import time

_lock = threading.Lock()


def _conn() -> sqlite3.Connection:
    c = sqlite3.connect(os.environ.get("MRS_DB", "/tmp/mrs.db"))
    c.execute("create table if not exists overrides(session text, rid text, theme text, ts real, "
              "primary key(session, rid))")
    c.execute("create table if not exists audit(id integer primary key, session text, ts real, "
              "action text, detail text)")
    return c


def log(session: str, action: str, detail: str) -> None:
    with _lock, _conn() as c:
        c.execute("insert into audit(session, ts, action, detail) values (?,?,?,?)",
                  (session, time.time(), action, detail))


def set_override(session: str, rid: str, theme: str) -> None:
    with _lock, _conn() as c:
        c.execute("insert or replace into overrides values (?,?,?,?)", (session, rid, theme, time.time()))
    log(session, "override", f"{rid} -> {theme}")


def overrides(session: str) -> dict[str, str]:
    with _lock, _conn() as c:
        return dict(c.execute("select rid, theme from overrides where session=?", (session,)).fetchall())


def audit(session: str) -> list[dict]:
    with _lock, _conn() as c:
        rows = c.execute("select ts, action, detail from audit where session=? order by id", (session,))
        return [{"ts": t, "action": a, "detail": d} for t, a, d in rows.fetchall()]
