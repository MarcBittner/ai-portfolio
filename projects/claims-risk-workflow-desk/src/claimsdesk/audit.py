"""Append-only hash-chained audit log: each entry hashes the previous entry, its kind, details and time."""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import UTC, datetime

GENESIS = "0" * 64


def _digest(prev: str, kind: str, detail: dict, at: str) -> str:
    body = json.dumps({"prev": prev, "kind": kind, "detail": detail, "at": at}, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(body.encode()).hexdigest()


class AuditLog:
    def __init__(self) -> None:
        self._entries: list[dict] = []
        self._lock = threading.Lock()

    def add(self, kind: str, detail: dict) -> dict:
        with self._lock:
            prev = self._entries[-1]["hash"] if self._entries else GENESIS
            at = datetime.now(UTC).isoformat(timespec="milliseconds")
            entry = {"seq": len(self._entries) + 1, "at": at, "kind": kind, "detail": detail, "prev": prev, "hash": _digest(prev, kind, detail, at)}
            self._entries.append(entry)
            return entry

    def entries(self) -> list[dict]:
        with self._lock:
            return [dict(e) for e in self._entries]

    def verify(self) -> bool:
        with self._lock:
            prev = GENESIS
            for entry in self._entries:
                if entry["prev"] != prev or entry["hash"] != _digest(prev, entry["kind"], entry["detail"], entry["at"]):
                    return False
                prev = entry["hash"]
            return True


def verify_entries(entries: list[dict]) -> bool:
    prev = GENESIS
    for entry in entries:
        if entry.get("prev") != prev or entry.get("hash") != _digest(prev, entry.get("kind", ""), entry.get("detail", {}), entry.get("at", "")):
            return False
        prev = entry["hash"]
    return True
