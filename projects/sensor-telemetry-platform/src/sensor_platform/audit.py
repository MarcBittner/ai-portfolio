"""Hash-chained audit log: every data access, retention change and platform approval is appended and
each entry commits to the hash of the one before it."""

from __future__ import annotations

import hashlib
import time
from typing import Any

GENESIS = "0" * 64


def _hash(prev: str, n: int, action: str, subject: str, detail: str) -> str:
    body = "|".join([prev, str(n), action, subject, detail])
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def append(self, action: str, subject: str, detail: str, at: str | None = None) -> dict[str, Any]:
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        n = len(self.entries) + 1
        entry = {
            "n": n,
            "at": at or time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "action": action,
            "subject": subject,
            "detail": detail,
            "prev": prev,
        }
        entry["hash"] = _hash(prev, n, action, subject, detail)
        self.entries.append(entry)
        return entry

    def verify(self) -> dict[str, Any]:
        prev = GENESIS
        for i, e in enumerate(self.entries, 1):
            expected = _hash(prev, e["n"], e["action"], e["subject"], e["detail"])
            if e["n"] != i or e["prev"] != prev or e["hash"] != expected:
                return {"ok": False, "entries": len(self.entries), "broken_at": i}
            prev = e["hash"]
        return {"ok": True, "entries": len(self.entries), "broken_at": None}

    def view(self, limit: int = 200) -> list[dict[str, Any]]:
        return [
            {"n": e["n"], "at": e["at"], "action": e["action"], "subject": e["subject"],
             "detail": e["detail"], "hash": e["hash"][:16], "prev": e["prev"][:16]}
            for e in self.entries[-limit:]
        ]
