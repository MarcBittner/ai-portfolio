"""Append-only, hash-chained audit log. Every lifecycle step, tool access and denial lands here."""

import hashlib
import json
import sqlite3
import threading
import time

GENESIS = "0" * 64
MAX_ENTRIES = 4000


def _hash(prev: str, seq: int, ts: float, run_id: str, kind: str, detail: dict) -> str:
    body = json.dumps({"seq": seq, "ts": ts, "run": run_id, "kind": kind, "detail": detail}, sort_keys=True)
    return hashlib.sha256((prev + body).encode()).hexdigest()


def verify_entries(entries: list[dict], anchor: str = GENESIS) -> tuple[bool, int | None]:
    prev = anchor
    for e in entries:
        if e["prev"] != prev or _hash(prev, e["seq"], e["ts"], e["run"], e["kind"], e["detail"]) != e["hash"]:
            return False, e["seq"]
        prev = e["hash"]
    return True, None


class AuditLog:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._db = sqlite3.connect(":memory:", check_same_thread=False)
        self._db.execute(
            "create table log (seq integer primary key, ts real, run text, kind text, detail text, prev text, hash text)"
        )
        self._anchor = GENESIS
        self._head = GENESIS
        self._seq = 0

    def append(self, run_id: str, kind: str, detail: dict | None = None) -> dict:
        detail = detail or {}
        with self._lock:
            self._seq += 1
            ts = round(time.time(), 3)
            digest = _hash(self._head, self._seq, ts, run_id, kind, detail)
            self._db.execute(
                "insert into log values (?,?,?,?,?,?,?)",
                (self._seq, ts, run_id, kind, json.dumps(detail, sort_keys=True), self._head, digest),
            )
            entry = {"seq": self._seq, "ts": ts, "run": run_id, "kind": kind, "detail": detail,
                     "prev": self._head, "hash": digest}
            self._head = digest
            if self._seq % 500 == 0:
                self._trim()
            return entry

    def _trim(self) -> None:
        count = self._db.execute("select count(*) from log").fetchone()[0]
        if count <= MAX_ENTRIES:
            return
        cut = self._seq - MAX_ENTRIES // 2
        row = self._db.execute("select hash from log where seq=?", (cut,)).fetchone()
        if row:
            self._db.execute("delete from log where seq<=?", (cut,))
            self._anchor = row[0]

    def entries(self, run_id: str | None = None) -> list[dict]:
        with self._lock:
            q = "select seq, ts, run, kind, detail, prev, hash from log"
            args: tuple = ()
            if run_id:
                q += " where run=?"
                args = (run_id,)
            rows = self._db.execute(q + " order by seq", args).fetchall()
        return [{"seq": r[0], "ts": r[1], "run": r[2], "kind": r[3], "detail": json.loads(r[4]),
                 "prev": r[5], "hash": r[6]} for r in rows]

    def verify(self) -> dict:
        entries = self.entries()
        ok, bad = verify_entries(entries, self._anchor)
        return {"ok": ok, "count": len(entries), "first_bad_seq": bad, "head": self._head}

    def tamper_check(self) -> dict:
        """Verify a copy with one record rewritten: shows the chain notices history edits."""
        entries = self.entries()
        if len(entries) < 3:
            return {"detected": None, "reason": "run a job first so there is history to tamper with"}
        copy = json.loads(json.dumps(entries))
        target = copy[len(copy) // 2]
        target["detail"] = {**target["detail"], "rewritten": True}
        ok, bad = verify_entries(copy, self._anchor)
        return {"detected": not ok, "tampered_seq": target["seq"], "first_bad_seq": bad,
                "original_chain_ok": verify_entries(entries, self._anchor)[0]}
