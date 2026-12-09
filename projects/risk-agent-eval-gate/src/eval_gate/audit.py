from __future__ import annotations

import hashlib
import json
import threading


class AuditLog:
    def __init__(self, keep: int = 500) -> None:
        self.entries: list[dict] = []
        self.keep = keep
        self._lock = threading.Lock()

    @staticmethod
    def _hash(entry: dict) -> str:
        return hashlib.sha256(json.dumps({k: v for k, v in entry.items() if k != "hash"}, sort_keys=True).encode()).hexdigest()

    def add(self, event: str, detail: dict) -> dict:
        with self._lock:
            entry = {"seq": self.entries[-1]["seq"] + 1 if self.entries else 1, "event": event, "detail": detail,
                     "prev": self.entries[-1]["hash"] if self.entries else "0" * 64}
            entry["hash"] = self._hash(entry)
            self.entries = [*self.entries, entry][-self.keep:]
            return entry

    def verify(self) -> bool:
        prev = None
        for e in self.entries:
            if e["hash"] != self._hash(e) or (prev is not None and e["prev"] != prev):
                return False
            prev = e["hash"]
        return True
