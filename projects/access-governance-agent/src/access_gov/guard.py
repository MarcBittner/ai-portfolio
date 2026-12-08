"""Scope guard, call budget and kill switch. Enforced in code below the planner: a misled or
prompt-injected planner still cannot make a tool leave scope or write."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from access_gov.directory import APPS, TENANT

READ_TOOLS = ("list_grants", "idp_get", "events", "exceptions")


class Blocked(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Killed(Blocked):
    pass


@dataclass
class Scope:
    tenant: str = TENANT
    apps: tuple[str, ...] = APPS
    tools: tuple[str, ...] = READ_TOOLS
    max_calls: int = 400


@dataclass
class Guard:
    scope: Scope = field(default_factory=Scope)
    used: int = 0
    killed: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def kill(self) -> None:
        self.killed.set()

    def check(self, tool: str, app: str | None = None, tenant: str | None = None) -> None:
        if self.killed.is_set():
            raise Killed("kill switch is on")
        if tool not in self.scope.tools:
            why = "writes need an approved proposal" if tool in ("revoke", "narrow", "set_expiry", "set_owner") else "unknown tool"
            raise Blocked(f"tool {tool} is not available to the agent: {why}")
        if tenant is not None and tenant != self.scope.tenant:
            raise Blocked(f"tenant {tenant} is outside the authorised scope [{self.scope.tenant}]")
        if app is not None and app not in self.scope.apps:
            raise Blocked(f"app {app} is outside the authorised scope {list(self.scope.apps)}")
        with self._lock:
            if self.used >= self.scope.max_calls:
                raise Blocked(f"call budget of {self.scope.max_calls} exhausted")
            self.used += 1
