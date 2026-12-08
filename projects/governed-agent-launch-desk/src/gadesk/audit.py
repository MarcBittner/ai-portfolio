"""Hash-chained audit log: each entry commits to the one before it."""

from __future__ import annotations

import hashlib
import json
import time

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def append(log: list[dict], kind: str, payload: dict) -> dict:
    entry = {"seq": len(log) + 1, "at": time.strftime("%H:%M:%S", time.gmtime()), "kind": kind,
             **payload, "prev": log[-1]["hash"] if log else GENESIS}
    entry["hash"] = _digest(entry)
    log.append(entry)
    return entry


def verify(log: list[dict]) -> dict:
    prev = GENESIS
    for e in log:
        if e["prev"] != prev or _digest(e) != e["hash"]:
            return {"ok": False, "broken_at": e["seq"], "entries": len(log)}
        prev = e["hash"]
    return {"ok": True, "broken_at": None, "entries": len(log)}
