import hashlib
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

GENESIS = "0" * 64


def canonical(value) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def link(prev: str, seq: int, at: str, actor: str, action: str, application: str, detail: str) -> str:
    return digest(canonical([prev, seq, at, actor, action, application, detail]))


class Store:
    def __init__(self, path: Path):
        self.path = path
        for old in path.parent.glob(path.name + "*"):
            old.unlink()
        with self._open() as db:
            db.execute("pragma journal_mode = wal")
            db.executescript((Path(__file__).parent / "schema.sql").read_text())

    @contextmanager
    def _open(self):
        db = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        db.row_factory = sqlite3.Row
        db.execute("pragma foreign_keys = on")
        db.execute("pragma synchronous = off")
        try:
            yield db
        finally:
            db.close()

    @contextmanager
    def write(self):
        """One writer at a time: whatever is read in here is still true when it commits."""
        with self._open() as db:
            db.execute("begin immediate")
            try:
                yield db
            except BaseException:
                db.execute("rollback")
                raise
            db.execute("commit")

    @contextmanager
    def read(self):
        with self._open() as db:
            db.execute("begin")
            yield db


def append(db, room: str, actor: str, action: str, application: str, detail: dict):
    last = db.execute("select seq, hash from audit where room = ? order by seq desc limit 1", (room,)).fetchone()
    seq, prev = (last["seq"] + 1, last["hash"]) if last else (1, GENESIS)
    at, text = now(), canonical(detail)
    db.execute(
        "insert into audit values (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (room, seq, at, actor, action, application, text, prev, link(prev, seq, at, actor, action, application, text)),
    )
