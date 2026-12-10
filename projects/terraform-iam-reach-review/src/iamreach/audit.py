from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime


class AuditLog:
    """Hash-chained: each entry commits to the one before it, so an edit anywhere breaks verification."""

    def __init__(self) -> None:
        self.entries: list[dict] = []

    @staticmethod
    def _digest(prev: str, body: dict) -> str:
        return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()

    def add(self, actor: str, event: str, detail: dict) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        body = {"seq": len(self.entries) + 1, "ts": datetime.now(UTC).strftime("%H:%M:%S"),
                "actor": actor, "event": event, "detail": detail}
        entry = {**body, "prev": prev, "hash": self._digest(prev, body)}
        self.entries.append(entry)
        return entry

    def verify(self) -> bool:
        prev = "0" * 64
        for e in self.entries:
            body = {k: e[k] for k in ("seq", "ts", "actor", "event", "detail")}
            if e["prev"] != prev or e["hash"] != self._digest(prev, body):
                return False
            prev = e["hash"]
        return True
