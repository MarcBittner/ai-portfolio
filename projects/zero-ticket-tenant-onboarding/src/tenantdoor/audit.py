from __future__ import annotations

import hashlib
import json


def append(log: list[dict], actor: str, action: str) -> None:
    prev = log[-1]["hash"] if log else "0" * 12
    entry = {"n": len(log) + 1, "actor": actor, "action": action, "prev": prev}
    entry["hash"] = hashlib.sha256(json.dumps(entry, sort_keys=True).encode()).hexdigest()[:12]
    log.append(entry)


def intact(log: list[dict]) -> bool:
    prev = "0" * 12
    for e in log:
        body = {k: v for k, v in e.items() if k != "hash"}
        if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:12] != e["hash"]:
            return False
        prev = e["hash"]
    return True
