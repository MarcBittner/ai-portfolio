"""Shared state in one SQLite row, so a restart of the process does not lose the released versions."""
import json
import sqlite3
import tempfile
import threading
from datetime import UTC, datetime
from pathlib import Path

from .rules import Rule
from .sample import FIRST_POLICY

PATH = Path(tempfile.gettempdir()) / "cashout-control-release-gate.db"
KEPT = 30
lock = threading.RLock()
_db: sqlite3.Connection | None = None


def _open() -> sqlite3.Connection:
    db = sqlite3.connect(PATH, check_same_thread=False, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS state (id INTEGER PRIMARY KEY CHECK (id = 1), body TEXT NOT NULL)")
    return db


def close():
    global _db
    with lock:
        if _db:
            _db.close()
        _db = None


def _first() -> dict:
    return {"versions": [version(1, FIRST_POLICY, "The rules live at the start", "Earlier release", "Earlier release", "Released before this log began")],
            "week": None}


def version(n, policy: list[Rule], change: str, author: str, approver: str, reason: str) -> dict:
    return {"n": n, "policy": [r.model_dump() for r in policy], "change": change, "author": author, "approver": approver,
            "reason": reason, "at": datetime.now(UTC).isoformat(timespec="seconds")}


def load() -> dict:
    global _db
    with lock:
        try:
            _db = _db or _open()
            row = _db.execute("SELECT body FROM state").fetchone()
            if row:
                return json.loads(row[0])
        except (sqlite3.DatabaseError, ValueError):
            close()
            PATH.unlink(missing_ok=True)
        return reset()


def save(state: dict) -> dict:
    global _db
    with lock:
        state["versions"] = state["versions"][-KEPT:]
        _db = _db or _open()
        _db.execute("INSERT INTO state VALUES (1, ?) ON CONFLICT (id) DO UPDATE SET body = excluded.body",
                    (json.dumps(state),))
        return state


def reset() -> dict:
    return save(_first())


def live(state: dict) -> tuple[int, list[Rule]]:
    last = state["versions"][-1]
    return last["n"], [Rule(**r) for r in last["policy"]]


def add_version(state: dict, policy, change, author, approver, reason) -> None:
    state["versions"].append(version(state["versions"][-1]["n"] + 1, policy, change, author, approver, reason))
