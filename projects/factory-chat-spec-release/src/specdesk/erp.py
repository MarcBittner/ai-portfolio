"""A stand-in for the ERP's item record: versions, conditional writes and one result per request key.

Each browser tab has its own copy, held in memory. The desk only uses open, read and write, which is what a real
adapter would have to offer.
"""
import hashlib
import json
import sqlite3
import threading

MAX_RECORDS = 600
SCHEMA = """
CREATE TABLE record (tab TEXT, sku TEXT, version INTEGER, data TEXT, PRIMARY KEY (tab, sku));
CREATE TABLE done (tab TEXT, key TEXT, version INTEGER, PRIMARY KEY (tab, key));
CREATE TABLE log (tab TEXT, sku TEXT, line TEXT);
"""


class Conflict(Exception):
    pass


class NoReply(Exception):
    """The request went out and no answer came back. It may or may not have been saved."""


class Erp:
    def __init__(self) -> None:
        self.db = sqlite3.connect(":memory:", check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()

    def open(self, tab: str, sku: str, version: int, record: dict) -> None:
        """After a restart the copy is gone, so the tab brings its last known record along."""
        with self.lock:
            made = self.db.execute("INSERT OR IGNORE INTO record VALUES (?,?,?,?)", (tab, sku, version, json.dumps(record)))
            if made.rowcount and self.db.execute("SELECT count(*) FROM record").fetchone()[0] > MAX_RECORDS:
                old = self.db.execute("SELECT tab FROM record ORDER BY rowid LIMIT 1").fetchone()[0]
                for table in ("record", "done", "log"):
                    self.db.execute(f"DELETE FROM {table} WHERE tab = ?", (old,))

    def read(self, tab: str, sku: str) -> dict:
        with self.lock:
            return self._read(tab, sku)

    def _read(self, tab: str, sku: str) -> dict:
        version, data = self.db.execute("SELECT version, data FROM record WHERE tab=? AND sku=?", (tab, sku)).fetchone()
        log = [r[0] for r in self.db.execute("SELECT line FROM log WHERE tab=? AND sku=? ORDER BY rowid", (tab, sku))]
        return {"version": version, "record": json.loads(data), "log": log[-12:]}

    def write(self, tab: str, sku: str, base: int, changes: dict, key: str) -> dict:
        with self.lock:
            now = self._read(tab, sku)
            if self.db.execute("SELECT 1 FROM done WHERE tab=? AND key=?", (tab, key)).fetchone():
                self._note(tab, sku, f"request {key}: already saved, nothing written")
                return self._read(tab, sku) | {"replay": True}
            if now["version"] != base:
                self._note(tab, sku, f"request {key}: refused, it was based on version {base}")
                raise Conflict
            if changes:
                self._save(tab, sku, now, changes)
                self.db.execute("INSERT INTO done VALUES (?,?,?)", (tab, key, base + 1))
                self._note(tab, sku, f"request {key}: version {base + 1} saved, {len(changes)} fields")
            return self._read(tab, sku) | {"replay": False}

    def edit_by_colleague(self, tab: str, sku: str) -> None:
        with self.lock:
            now = self._read(tab, sku)
            days = (now["record"].get("LEAD_DAYS") or 40) + 5
            self._save(tab, sku, now, {"LEAD_DAYS": days})
            self._note(tab, sku, f"colleague: version {now['version'] + 1} saved, LEAD_DAYS = {days:g}")

    def _save(self, tab: str, sku: str, now: dict, changes: dict) -> None:
        self.db.execute("UPDATE record SET version=?, data=? WHERE tab=? AND sku=?",
                        (now["version"] + 1, json.dumps(now["record"] | changes), tab, sku))

    def _note(self, tab: str, sku: str, line: str) -> None:
        self.db.execute("INSERT INTO log VALUES (?,?,?)", (tab, sku, line))


def request_key(sku: str, base: int, changes: dict) -> str:
    """The same change to the same version is the same request, so trying again can never write twice."""
    return hashlib.sha256(json.dumps([sku, base, changes], sort_keys=True).encode()).hexdigest()[:10]
