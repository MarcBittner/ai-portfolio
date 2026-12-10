"""Append-only log in which every entry carries the hash of the one before."""

import hashlib
import json

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def append(log: list, actor: str, event: str, detail: str) -> None:
    entry = {
        "seq": len(log) + 1,
        "actor": actor,
        "event": event,
        "detail": detail,
        "prev": log[-1]["hash"] if log else GENESIS,
    }
    entry["hash"] = _digest(entry)
    log.append(entry)


def verify(log: list) -> dict:
    prev = GENESIS
    for entry in log:
        if entry["prev"] != prev or entry["hash"] != _digest(entry):
            return {"ok": False, "broken_at": entry["seq"], "entries": len(log)}
        prev = entry["hash"]
    return {"ok": True, "broken_at": None, "entries": len(log)}
