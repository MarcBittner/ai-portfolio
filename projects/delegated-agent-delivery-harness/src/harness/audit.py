from __future__ import annotations

import hashlib
import json

ZERO = "0" * 64


def _digest(prev: str, body: dict) -> str:
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True)).encode()).hexdigest()


def append(log: list[dict], **body) -> dict:
    prev = log[-1]["hash"] if log else ZERO
    body = {"seq": len(log) + 1, **body}
    entry = {**body, "prev": prev, "hash": _digest(prev, body)}
    log.append(entry)
    return entry


def verify(log: list[dict]) -> dict:
    prev = ZERO
    for e in log:
        body = {k: v for k, v in e.items() if k not in ("prev", "hash")}
        if e["prev"] != prev or e["hash"] != _digest(prev, body):
            return {"ok": False, "broken_at": e["seq"]}
        prev = e["hash"]
    return {"ok": True, "entries": len(log)}
