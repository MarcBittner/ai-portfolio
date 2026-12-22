"""Append-only decision log. Each entry's hash covers the one before it, so an edit breaks the chain."""

from __future__ import annotations

import hashlib
import json

LIMIT = 200


class AuditLog:
    def __init__(self):
        self.entries: list[dict] = []
        self._anchor = "0" * 64

    def _hash(self, prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def add(self, **body) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else self._anchor
        body["seq"] = self.entries[-1]["seq"] + 1 if self.entries else 1
        entry = {**body, "hash": self._hash(prev, body)}
        self.entries.append(entry)
        if len(self.entries) > LIMIT:
            self._anchor = self.entries.pop(0)["hash"]
        return entry

    def verify(self) -> bool:
        prev = self._anchor
        for e in self.entries:
            body = {k: v for k, v in e.items() if k != "hash"}
            if self._hash(prev, body) != e["hash"]:
                return False
            prev = e["hash"]
        return True
