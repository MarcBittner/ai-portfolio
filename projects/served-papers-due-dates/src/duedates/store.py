"""One SQLite file for each firm of each visitor. The session says which file is opened and nothing else does,
so no query carries a firm filter that could be left out."""

import secrets
import shutil
import sqlite3
import threading
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path

from .matter import SAMPLE

MAX_VISITORS = 200
TABLES = """
CREATE TABLE matter (id TEXT PRIMARY KEY, found INTEGER NOT NULL DEFAULT 0);
CREATE TABLE entry (id TEXT PRIMARY KEY, seq INTEGER UNIQUE NOT NULL, added TEXT);
CREATE TABLE paper (id TEXT PRIMARY KEY, key TEXT UNIQUE NOT NULL);
CREATE TABLE line (id TEXT PRIMARY KEY, event TEXT UNIQUE NOT NULL);
CREATE TABLE approval (id TEXT PRIMARY KEY, event TEXT NOT NULL, fingerprint TEXT NOT NULL, day TEXT NOT NULL);
"""
EVENTS = ("admissions_answer", "expert_names", "discovery_close", "pretrial_lists", "trial")
# Firm B sent the statements and received the same order; it never had Firm A's inbox.
OWN_PAPERS = {"A": ("email", "statements", "order"), "B": ("statements", "order")}


def new_id(kind: str) -> str:
    return f"{kind}_{secrets.token_urlsafe(9)}"


def create(path: Path, firm: str) -> None:
    path.unlink(missing_ok=True)
    db = sqlite3.connect(path)
    with db:
        db.executescript(TABLES)
        db.execute("INSERT INTO matter (id) VALUES (?)", (new_id("case"),))
        db.execute("INSERT INTO entry (id, seq) VALUES (?, 0)", (new_id("state"),))
        keys = list(OWN_PAPERS[firm]) + [p for p in SAMPLE["next"] if firm == "A"]
        db.executemany("INSERT INTO paper VALUES (?, ?)", [(new_id("paper"), k) for k in keys])
        db.executemany("INSERT INTO line VALUES (?, ?)", [(new_id("line"), e) for e in EVENTS])
    db.close()


class Visitors:
    def __init__(self, root: Path):
        # A restart starts from empty: no file of an earlier visitor stays.
        shutil.rmtree(root, ignore_errors=True)
        root.mkdir(parents=True)
        self.root = root
        self.sessions: OrderedDict[str, str] = OrderedDict()
        self.lock = threading.RLock()

    def _fresh(self, sid: str) -> None:
        folder = self.root / sid
        folder.mkdir(exist_ok=True)
        for firm in OWN_PAPERS:
            create(folder / f"firm-{firm.lower()}.db", firm)

    def start(self) -> str:
        with self.lock:
            while len(self.sessions) >= MAX_VISITORS:
                old, _ = self.sessions.popitem(last=False)
                shutil.rmtree(self.root / old, ignore_errors=True)
            sid = secrets.token_urlsafe(24)
            self._fresh(sid)
            self.sessions[sid] = "A"
            return sid

    def firm(self, sid: str | None) -> str | None:
        with self.lock:
            return self.sessions.get(sid or "")

    def switch(self, sid: str) -> None:
        with self.lock:
            self.sessions[sid] = "B" if self.sessions[sid] == "A" else "A"

    def reset(self, sid: str) -> None:
        with self.lock:
            self._fresh(sid)

    @contextmanager
    def database(self, sid: str):
        """The signed-in firm's file, held by one request at a time."""
        with self.lock:
            firm = self.sessions[sid]
            db = sqlite3.connect(self.root / sid / f"firm-{firm.lower()}.db")
            try:
                with db:
                    yield firm, db
            finally:
                db.close()
