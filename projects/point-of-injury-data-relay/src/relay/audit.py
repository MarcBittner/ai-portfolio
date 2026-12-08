"""Hash-chained access log and role-scoped views."""
from __future__ import annotations

import hashlib
import hmac
import json

from .edge import GENESIS

ROLES = {
    "medic": {"fields": ("hr", "sbp", "spo2", "rr", "temp"), "identity": "callsign"},
    "evac": {"fields": ("hr", "sbp", "spo2"), "identity": "callsign"},
    "records": {"fields": ("hr", "sbp", "spo2", "rr", "temp"), "identity": "pseudonym"},
}


def pseudonym(casualty: str) -> str:
    return "P-" + hmac.new(b"records-salt", casualty.encode(), hashlib.sha256).hexdigest()[:8]


def scope(role: str, casualty: str, readings: list[dict]) -> dict:
    if role not in ROLES:
        raise KeyError(role)
    spec = ROLES[role]
    pseud = spec["identity"] == "pseudonym"
    return {
        "role": role,
        "subject": pseudonym(casualty) if pseud else casualty,
        "fields": list(spec["fields"]),
        "readings": [{"ts": r["ts"], **{f: r[f] for f in spec["fields"]}} for r in readings],
    }


class AuditLog:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    def append(self, actor: str, action: str, target: str) -> dict:
        prev = self.entries[-1]["hash"] if self.entries else GENESIS
        e = {"n": len(self.entries), "actor": actor, "action": action, "target": target, "prev": prev}
        e["hash"] = hashlib.sha256(json.dumps(e, sort_keys=True).encode()).hexdigest()
        self.entries.append(e)
        return e

    def verify(self) -> dict:
        prev = GENESIS
        for e in self.entries:
            body = {k: e[k] for k in ("n", "actor", "action", "target", "prev")}
            if e["prev"] != prev or hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest() != e["hash"]:
                return {"ok": False, "broken_at": e["n"], "entries": len(self.entries)}
            prev = e["hash"]
        return {"ok": True, "broken_at": None, "entries": len(self.entries)}
