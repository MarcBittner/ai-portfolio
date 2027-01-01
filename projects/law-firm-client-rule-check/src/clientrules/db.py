"""One row per visitor, in a throwaway SQLite file."""

import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path

KEEP_ROWS = 5000


def _connect() -> sqlite3.Connection:
    path = Path(os.environ.get("DB_PATH", "/tmp/clientrules/state.db"))
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=5)
    con.execute("CREATE TABLE IF NOT EXISTS visitor (sid TEXT PRIMARY KEY, state TEXT NOT NULL, seen INTEGER)")
    return con


def load(sid: str) -> dict | None:
    with closing(_connect()) as con:
        row = con.execute("SELECT state FROM visitor WHERE sid = ?", (sid,)).fetchone()
    return json.loads(row[0]) if row else None


def save(sid: str, state: dict) -> None:
    with closing(_connect()) as con, con:
        con.execute("INSERT OR REPLACE INTO visitor VALUES (?, ?, unixepoch())", (sid, json.dumps(state)))
        con.execute("DELETE FROM visitor WHERE sid NOT IN (SELECT sid FROM visitor ORDER BY seen DESC, rowid DESC LIMIT ?)",
                    (KEEP_ROWS,))


def forget(sid: str) -> None:
    with closing(_connect()) as con, con:
        con.execute("DELETE FROM visitor WHERE sid = ?", (sid,))
