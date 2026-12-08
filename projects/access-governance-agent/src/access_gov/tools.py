"""The only way the agent touches the tenant: four read-only tools behind the guard.
Each result carries a digest so a finding's evidence can be replayed and compared."""
from __future__ import annotations

import copy
import hashlib
import json

from access_gov.directory import Directory
from access_gov.guard import Guard


def digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:12]


class Toolbox:
    def __init__(self, directory: Directory, guard: Guard):
        self.dir = directory
        self.guard = guard

    def call(self, tool: str, **args) -> dict:
        self.guard.check(tool, app=args.get("app"), tenant=args.get("tenant"))
        data = getattr(self, f"_{tool}")(**{k: v for k, v in args.items() if k != "tenant"})
        return {"tool": tool, "args": args, "data": data, "digest": digest(data)}

    def _list_grants(self, app: str) -> list[dict]:
        return copy.deepcopy(sorted(self.dir.grants_for(app), key=lambda g: g["id"]))

    def _idp_get(self, identity: str) -> dict:
        i = self.dir.identities.get(identity)
        return {"identity": identity, **i} if i else {"identity": identity, "kind": "unknown", "status": "unknown"}

    def _events(self, grant: str, days: int = 90) -> list[dict]:
        if grant not in self.dir.grants or self.dir.grants[grant]["app"] not in self.guard.scope.apps:
            return []
        return [e for e in self.dir.events.get(grant, []) if e["day"] <= days]

    def _exceptions(self, identity: str) -> dict | None:
        return self.dir.exceptions.get(identity)


def replay(evidence: dict) -> bool:
    """Re-run an evidence item's tool call on a fresh tenant; true when the digest matches."""
    tb = Toolbox(Directory(), Guard())
    out = tb.call(evidence["tool"], **evidence["args"])
    return out["digest"] == evidence["digest"]
