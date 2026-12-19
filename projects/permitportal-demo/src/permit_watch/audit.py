"""Hash-chained, append-only audit log. Each entry commits to the previous one, so editing any past entry
breaks every hash after it."""
from __future__ import annotations

import hashlib
import json

GENESIS = "0" * 64
FIELDS = ("seq", "ts", "actor", "tool", "args", "decision", "detail", "result")


def _digest(entry: dict, prev: str) -> str:
    body = {k: entry[k] for k in FIELDS}
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256((prev + raw).encode()).hexdigest()


class AuditLog:
    def __init__(self, day: str):
        self.day = day
        self.entries: list[dict] = []

    def add(self, tool: str, args: dict, decision: str, detail: str, result: str = "", actor: str = "agent") -> dict:
        seq = len(self.entries) + 1
        e = {"seq": seq, "ts": f"{self.day}T02:{(seq // 60) % 60:02d}:{seq % 60:02d}Z", "actor": actor,
             "tool": tool, "args": args, "decision": decision, "detail": detail, "result": result}
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        e["prev"] = prev
        e["hash"] = _digest(e, prev)
        self.entries.append(e)
        return e


def verify(entries: list[dict]) -> dict:
    prev = GENESIS
    for i, e in enumerate(entries):
        try:
            ok = e.get("prev") == prev and e.get("hash") == _digest(e, prev)
        except KeyError:
            return {"ok": False, "checked": i, "broken_at": e.get("seq", i + 1), "reason": "entry is missing fields"}
        if not ok:
            why = "previous hash does not match" if e.get("prev") != prev else "entry content does not match its hash"
            return {"ok": False, "checked": i, "broken_at": e["seq"], "reason": why}
        prev = e["hash"]
    return {"ok": True, "checked": len(entries), "broken_at": None, "reason": "every entry matches its hash and its predecessor"}
