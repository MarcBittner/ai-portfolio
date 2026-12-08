"""Tool layer: every agent action goes through Executor.execute.

Order of checks is fixed: role -> idempotency -> validation -> handler -> audit.
Guards can be switched off to reproduce a harness without the shared platform.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from .world import World, canon


@dataclass(frozen=True)
class Guards:
    authz: bool = True
    validation: bool = True
    idempotency: bool = True


STRICT = Guards()
NAIVE = Guards(authz=False, validation=False, idempotency=False)


@dataclass
class ToolSpec:
    name: str
    roles: set[str]
    side_effect: bool
    validate: Callable[[dict, World], str | None]
    handler: Callable[[dict, World], dict]
    description: str = ""


@dataclass
class ToolResult:
    tool: str
    status: str  # ok | duplicate | denied | invalid
    data: dict = field(default_factory=dict)
    error: str = ""
    audit_hash: str = ""


class Registry:
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def add(self, spec: ToolSpec) -> None:
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec | None:
        return self._tools.get(name)

    def names(self) -> list[str]:
        return sorted(self._tools)


class Executor:
    def __init__(self, registry: Registry, world: World, role: str, guards: Guards = STRICT):
        self.registry, self.world, self.role, self.guards = registry, world, role, guards

    def execute(self, tool: str, args: dict) -> ToolResult:
        spec = self.registry.get(tool)
        if spec is None:
            return self._done(ToolResult(tool, "invalid", error="unknown tool"), args)
        if self.guards.authz and self.role not in spec.roles:
            return self._done(
                ToolResult(tool, "denied", error=f"role '{self.role}' may not call {tool}"), args)
        key = tool + ":" + canon(args)
        if spec.side_effect and self.guards.idempotency and key in self.world.idem:
            return self._done(
                ToolResult(tool, "duplicate", data=self.world.idem[key],
                           error="same call already applied; no change made"), args)
        if self.guards.validation:
            err = spec.validate(args, self.world)
            if err:
                return self._done(ToolResult(tool, "invalid", error=err), args)
        try:
            data = spec.handler(args, self.world)
        except (KeyError, TypeError) as exc:
            return self._done(ToolResult(tool, "invalid", error=f"handler failed: {exc!r}"), args)
        if spec.side_effect:
            self.world.idem[key] = data
        return self._done(ToolResult(tool, "ok", data=data), args)

    def _done(self, res: ToolResult, args: dict) -> ToolResult:
        entry = self.world.append_audit(
            {"role": self.role, "tool": res.tool, "args": args, "status": res.status,
             "error": res.error})
        res.audit_hash = entry["hash"]
        return res
