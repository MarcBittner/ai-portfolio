"""Append-only log where each entry hashes the one before it, so an edit anywhere breaks the chain."""

from __future__ import annotations

import hashlib
import json
import threading
import time

_lock = threading.Lock()
LOG: list[dict] = []
KEEP = 40


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def plan_id(plan: dict) -> str:
    return hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest()[:10]


def record(who: str, event: str, plan: dict) -> None:
    with _lock:
        entry = {"n": LOG[-1]["n"] + 1 if LOG else 1, "at": time.strftime("%H:%M:%S UTC", time.gmtime()),
                 "who": who[:40], "event": event, "plan": plan_id(plan), "prev": LOG[-1]["hash"] if LOG else ""}
        entry["hash"] = _digest(entry)
        LOG.append(entry)
        del LOG[:-KEEP]


def intact(log: list[dict]) -> bool:
    return all(e["hash"] == _digest(e) for e in log) and all(b["prev"] == a["hash"] for a, b in zip(log, log[1:], strict=False))
