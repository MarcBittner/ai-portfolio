from __future__ import annotations

import hashlib
import json
import threading
from typing import Any

from .data import CONNECTORS, ROLES


class Denied(Exception):
    pass


class Audit:
    def __init__(self) -> None:
        self.entries: list[dict[str, Any]] = []

    def add(self, actor: str, action: str, detail: dict[str, Any], ok: bool) -> None:
        prev = self.entries[-1]["hash"] if self.entries else "0" * 16
        body = {"n": len(self.entries) + 1, "actor": actor, "action": action, "detail": detail, "ok": ok, "prev": prev}
        body["hash"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]
        self.entries.append(body)

    def verify(self) -> dict[str, Any]:
        prev = "0" * 16
        for e in self.entries:
            body = {k: v for k, v in e.items() if k != "hash"}
            ok = body["prev"] == prev and hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16] == e["hash"]
            if not ok:
                return {"intact": False, "broken_at": e["n"]}
            prev = e["hash"]
        return {"intact": True, "entries": len(self.entries)}


class Connectors:
    def __init__(self, audit: Audit) -> None:
        self.audit = audit
        self.reg = {c["id"]: c for c in CONNECTORS}
        self.effects: list[dict[str, Any]] = []
        self.lock = threading.Lock()

    def call(self, role: str, tool: str, args: dict[str, Any], approved_by: str | None = None) -> dict[str, Any]:
        c = self.reg.get(tool)
        who = f"agent:{role}"
        if c is None:
            self.audit.add(who, "tool refused", {"tool": tool, "why": "not in the approved registry"}, False)
            raise Denied(f"{tool} is not in the approved connector registry")
        if role not in c["roles"]:
            self.audit.add(who, "tool refused", {"tool": tool, "why": f"role {role} has no grant"}, False)
            raise Denied(f"role {ROLES[role]['label']} has no grant for {tool}")
        if c["scope"] == "write":
            if not approved_by:
                self.audit.add(who, "tool refused", {"tool": tool, "why": "write without human approval"}, False)
                raise Denied(f"{tool} writes to {c['system']} and needs a person's approval")
            with self.lock:
                self.effects.append({"tool": tool, "system": c["system"], "args": args, "approved_by": approved_by})
            self.audit.add(who, "write", {"tool": tool, "approved_by": approved_by, "args": args}, True)
            return {"done": True}
        self.audit.add(who, "read", {"tool": tool, "args": args}, True)
        return {"done": True}
