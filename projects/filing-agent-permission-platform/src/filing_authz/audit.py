"""Append-only audit trail. Each entry carries the hash of the one before it."""
from __future__ import annotations

import hashlib
import json
import time

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def append(log: list[dict], **fields) -> dict:
    entry = {"seq": len(log) + 1, "at": time.strftime("%H:%M:%SZ", time.gmtime()),
             "prev": log[-1]["hash"] if log else GENESIS, **fields}
    entry["hash"] = _digest(entry)
    log.append(entry)
    return entry


def verify(log: list[dict]) -> dict:
    prev = GENESIS
    for i, e in enumerate(log, 1):
        if e["seq"] != i or e["prev"] != prev or _digest(e) != e["hash"]:
            return {"ok": False, "entries": len(log), "broken_at": i}
        prev = e["hash"]
    return {"ok": True, "entries": len(log), "broken_at": None}
