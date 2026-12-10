"""Hash-chained change record: assessed, approved, executed, validated, closed."""

from __future__ import annotations

import hashlib
import json
import time


def append(record: list[dict], stage: str, who: str, detail: str) -> None:
    entry = {"stage": stage, "who": who, "detail": detail, "at": time.strftime("%H:%M:%S UTC", time.gmtime()),
             "prev": record[-1]["hash"] if record else ""}
    entry["hash"] = _digest(entry)
    record.append(entry)


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def verify(record: list[dict]) -> bool:
    prev = ""
    for entry in record:
        if entry["prev"] != prev or entry["hash"] != _digest(entry):
            return False
        prev = entry["hash"]
    return True
