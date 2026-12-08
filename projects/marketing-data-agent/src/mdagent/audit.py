from __future__ import annotations

import itertools
import time


class AuditLog:
    def __init__(self, cap: int = 500):
        self.cap = cap
        self.entries: list[dict] = []
        self._ids = itertools.count(1)

    def add(self, event: str, ref, detail: str = "") -> dict:
        e = {"seq": next(self._ids), "ts": time.strftime("%H:%M:%S"), "event": event,
             "ref": ref, "detail": detail}
        self.entries.append(e)
        del self.entries[: -self.cap]
        return e
