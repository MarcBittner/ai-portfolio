"""Parse `terraform show -json` plan output into resources and a dependency graph."""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass, field

MAX_RESOURCES = 2000


class PlanError(ValueError):
    pass


@dataclass
class Resource:
    address: str
    type: str
    name: str
    actions: list[str]
    after: dict
    deps: set[str] = field(default_factory=set)

    @property
    def cloud(self) -> str:
        if self.type.startswith("aws_"):
            return "aws"
        if self.type.startswith("azurerm_"):
            return "azure"
        return "other"

    @property
    def live(self) -> bool:
        return "delete" not in self.actions or "create" in self.actions


def _refs(node, out: set[str]) -> None:
    if isinstance(node, dict):
        for key, val in node.items():
            if key == "references" and isinstance(val, list):
                for ref in val:
                    if isinstance(ref, str):
                        parts = ref.split(".")
                        if len(parts) >= 2 and not ref.startswith(("var.", "local.", "data.")):
                            out.add(".".join(parts[:2]))
            else:
                _refs(val, out)
    elif isinstance(node, list):
        for item in node:
            _refs(item, out)


class Plan:
    def __init__(self, resources: dict[str, Resource]):
        self.resources = resources
        self._dependents: dict[str, set[str]] = {a: set() for a in resources}
        for res in resources.values():
            res.deps = {d for d in res.deps if d in resources and d != res.address}
            for dep in res.deps:
                self._dependents[dep].add(res.address)

    @classmethod
    def parse(cls, doc) -> Plan:
        if isinstance(doc, (str, bytes)):
            try:
                doc = json.loads(doc)
            except json.JSONDecodeError as exc:
                raise PlanError(f"not valid JSON: {exc.msg}") from exc
        if not isinstance(doc, dict) or not isinstance(doc.get("resource_changes"), list):
            raise PlanError("expected a `terraform show -json` plan with a resource_changes list")
        changes = doc["resource_changes"]
        if len(changes) > MAX_RESOURCES:
            raise PlanError(f"plan has more than {MAX_RESOURCES} resource changes")
        resources: dict[str, Resource] = {}
        for rc in changes:
            if not isinstance(rc, dict):
                raise PlanError("resource_changes entries must be objects")
            change = rc.get("change") or {}
            actions = change.get("actions") or ["no-op"]
            after = change.get("after") or {}
            addr, rtype = rc.get("address"), rc.get("type")
            if not isinstance(addr, str) or not isinstance(rtype, str):
                raise PlanError("each resource change needs string address and type")
            if not isinstance(actions, list) or not isinstance(after, dict):
                raise PlanError(f"{addr}: malformed change block")
            resources[addr] = Resource(addr, rtype, str(rc.get("name", addr)),
                                       [str(a) for a in actions], copy.deepcopy(after))
        cfg = ((doc.get("configuration") or {}).get("root_module") or {}).get("resources") or []
        for entry in cfg if isinstance(cfg, list) else []:
            if isinstance(entry, dict) and entry.get("address") in resources:
                found: set[str] = set()
                _refs(entry.get("expressions") or {}, found)
                _refs(entry.get("depends_on") or [], found)
                resources[entry["address"]].deps |= {f for f in found if f in resources}
        return cls(resources)

    def dependents(self, address: str) -> list[str]:
        seen: set[str] = set()
        stack = [address]
        while stack:
            for nxt in self._dependents.get(stack.pop(), ()):
                if nxt not in seen:
                    seen.add(nxt)
                    stack.append(nxt)
        return sorted(seen)

    def clone(self) -> Plan:
        copies = {a: Resource(r.address, r.type, r.name, list(r.actions),
                              copy.deepcopy(r.after), set(r.deps))
                  for a, r in self.resources.items()}
        return Plan(copies)

    def summary(self) -> list[dict]:
        return [{"address": r.address, "type": r.type, "cloud": r.cloud,
                 "actions": r.actions, "deps": sorted(r.deps),
                 "dependents": len(self.dependents(r.address))}
                for r in self.resources.values()]
