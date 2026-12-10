"""Hash-chained security log: each entry commits to the one before it, so an edit is detectable."""

from __future__ import annotations

import hashlib
import json
import time

GENESIS = "0" * 64


def _digest(entry: dict) -> str:
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def append(log: list[dict], case: dict, verdict: dict) -> dict:
    prev = log[-1] if log else None
    entry = {"seq": prev["seq"] + 1 if prev else 1, "at": time.strftime("%H:%M:%S", time.gmtime()),
             "tenant": case["tenant"], "agent": case["agent"], "tool": case["tool"], "case": case["id"],
             "verdict": verdict["decision"], "rules": verdict["rules"],
             "exfiltration": any(r.startswith(("G3", "G4")) for r in verdict["rules"]),
             "prev": prev["hash"] if prev else GENESIS}
    entry["hash"] = _digest(entry)
    log.append(entry)
    return entry


def verify(log: list[dict], anchor: str = GENESIS) -> dict:
    prev = anchor
    for e in log:
        if e["prev"] != prev or e["hash"] != _digest(e):
            return {"ok": False, "broken_at": e["seq"]}
        prev = e["hash"]
    return {"ok": True, "broken_at": None}
