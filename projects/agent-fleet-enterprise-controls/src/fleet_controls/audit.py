"""Append-only audit log with a SHA-256 hash chain.

Each entry commits to the previous entry's hash, so editing, deleting or
reordering any earlier entry breaks verification from that point on.
"""

import hashlib
import json
import time

GENESIS = "0" * 64


def _digest(prev: str, body: dict) -> str:
    raw = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256((prev + raw).encode()).hexdigest()


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def append(self, event: str, actor: str, **fields) -> dict:
        body = {"seq": len(self.entries), "ts": round(time.time(), 3), "event": event, "actor": actor, **fields}
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        entry = {**body, "prev": prev, "hash": _digest(prev, body)}
        self.entries.append(entry)
        return entry

    def verify(self) -> dict:
        prev = GENESIS
        for i, e in enumerate(self.entries):
            body = {k: v for k, v in e.items() if k not in ("prev", "hash")}
            if e["seq"] != i or e["prev"] != prev or e["hash"] != _digest(prev, body):
                return {"ok": False, "entries": len(self.entries), "first_bad": i}
            prev = e["hash"]
        return {"ok": True, "entries": len(self.entries), "first_bad": None}

    def tamper(self, index: int) -> bool:
        if not 0 <= index < len(self.entries):
            return False
        e = self.entries[index]
        e["decision"] = "allow" if e.get("decision") != "allow" else "deny"
        e["tampered"] = True
        return True

    def jsonl(self) -> str:
        return "".join(json.dumps(e, sort_keys=True) + "\n" for e in self.entries)

    def cef(self) -> str:
        sev = {"deny": 8, "approve": 5, "allow": 2}
        lines = []
        for e in self.entries:
            ext = f"suser={e['actor']} act={e.get('kind', '')} cs1={e.get('value', '')} outcome={e.get('decision', '')}"
            ext = ext.replace("\n", " ")
            lines.append(
                f"CEF:0|fleet-controls|agent-gateway|1.0|{e['event']}|{e['event']}|{sev.get(e.get('decision'), 3)}|"
                f"seq={e['seq']} {ext} cs2={','.join(e.get('rules', []))} hash={e['hash']}"
            )
        return "\n".join(lines) + "\n"
