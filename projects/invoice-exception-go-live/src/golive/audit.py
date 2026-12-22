"""Append-only trail; each entry carries the hash of the one before."""

import hashlib
import json
from datetime import UTC, datetime


def digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def append(trail: list, actor: str, event: str, detail: str) -> dict:
    entry = {"seq": len(trail) + 1, "at": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S"),
             "actor": actor, "event": event, "detail": detail, "prev": trail[-1]["hash"] if trail else ""}
    entry["hash"] = digest(entry)
    trail.append(entry)
    return entry


def verify(trail: list) -> int:
    """Returns the number of the first broken entry, or 0 when the chain holds."""
    prev = ""
    for i, e in enumerate(trail, 1):
        if e["seq"] != i or e["prev"] != prev or e["hash"] != digest(e):
            return i
        prev = e["hash"]
    return 0
