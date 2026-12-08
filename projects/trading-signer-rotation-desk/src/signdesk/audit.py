from __future__ import annotations

import hashlib
import json

GENESIS = "0" * 64


def _digest(prev: str, seq: int, kind: str, detail: dict) -> str:
    return hashlib.sha256(json.dumps([prev, seq, kind, detail], sort_keys=True).encode()).hexdigest()


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def add(self, kind: str, **detail) -> None:
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        seq = len(self.entries) + 1
        self.entries.append({"seq": seq, "kind": kind, "detail": detail, "prev": prev, "hash": _digest(prev, seq, kind, detail)})


def verify(entries: list[dict]) -> int | None:
    """Sequence number of the first broken entry, or None when the chain holds."""
    prev = GENESIS
    for e in entries:
        if e["prev"] != prev or e["hash"] != _digest(prev, e["seq"], e["kind"], e["detail"]):
            return e["seq"]
        prev = e["hash"]
    return None
