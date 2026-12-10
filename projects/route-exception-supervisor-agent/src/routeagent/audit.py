"""Append-only audit log; each entry hashes the one before it, so an edit anywhere is detectable."""

import hashlib
import json
from datetime import UTC, datetime


def _digest(entry: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in entry.items() if k != "hash"}, sort_keys=True).encode()).hexdigest()[:16]


def append(log: list[dict], **fields) -> dict:
    entry = {"n": log[-1]["n"] + 1 if log else 1, "at": datetime.now(UTC).strftime("%H:%M:%S UTC"), "prev": log[-1]["hash"] if log else "start", **fields}
    entry["hash"] = _digest(entry)
    log.append(entry)
    return entry


def intact(log: list[dict]) -> bool:
    prev = log[0]["prev"] if log and log[0]["n"] > 1 else "start"
    for e in log:
        if e["prev"] != prev or e["hash"] != _digest(e):
            return False
        prev = e["hash"]
    return True
