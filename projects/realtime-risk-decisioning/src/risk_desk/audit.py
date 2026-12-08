"""Hash-chained audit log: editing or removing an earlier entry breaks verification."""

from __future__ import annotations

import hashlib
import json

GENESIS = "0" * 64


def _digest(prev: str, body: dict) -> str:
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


def append(log: list[dict], actor: str, event: str, detail: dict) -> dict:
    body = {"seq": len(log) + 1, "actor": actor, "event": event, "detail": detail}
    prev = log[-1]["hash"] if log else GENESIS
    entry = {**body, "prev": prev, "hash": _digest(prev, body)}
    log.append(entry)
    return entry


def verify(log: list[dict]) -> dict:
    prev = GENESIS
    for i, e in enumerate(log, 1):
        body = {k: e[k] for k in ("seq", "actor", "event", "detail")}
        if e["seq"] != i or e["prev"] != prev or e["hash"] != _digest(prev, body):
            return {"ok": False, "broken_at": i, "entries": len(log)}
        prev = e["hash"]
    return {"ok": True, "broken_at": None, "entries": len(log)}
