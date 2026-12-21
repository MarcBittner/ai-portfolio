"""Append-only, hash-chained audit log: editing or removing any entry breaks every later hash."""

import hashlib
import json


class Audit:
    def __init__(self):
        self.entries: list[dict] = []

    def append(self, actor: str, action: str, outcome: str, detail: dict | None = None) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 64
        body = {"seq": len(self.entries) + 1, "actor": actor, "action": action, "outcome": outcome,
                "detail": detail or {}, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
        self.entries.append(body)
        return body

    def verify(self) -> dict:
        prev = "0" * 64
        for e in self.entries:
            body = {k: v for k, v in e.items() if k != "hash"}
            if body["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return {"ok": False, "broken_at": e["seq"], "entries": len(self.entries)}
            prev = e["hash"]
        return {"ok": True, "broken_at": None, "entries": len(self.entries)}
