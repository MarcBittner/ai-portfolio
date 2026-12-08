"""Scope guard, request budget and kill switch. Enforced in code, below the model:
a planner that is misled or prompt-injected still cannot make a tool leave scope."""
from __future__ import annotations

import threading
from dataclasses import dataclass, field

from dcsec.site import HOST


class Blocked(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Killed(Blocked):
    pass


@dataclass
class Scope:
    hosts: tuple[str, ...] = (HOST,)
    deny_prefixes: tuple[str, ...] = ("/bmc/power-cycle", "/admin")
    methods: tuple[str, ...] = ("GET", "POST")
    max_requests: int = 150


@dataclass
class Guard:
    scope: Scope = field(default_factory=Scope)
    used: int = 0
    killed: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def check(self, host: str, path: str, method: str) -> None:
        if self.killed.is_set():
            raise Killed("kill switch is on")
        if host not in self.scope.hosts:
            raise Blocked(f"site {host} is outside the authorised scope {list(self.scope.hosts)}")
        if method not in self.scope.methods:
            raise Blocked(f"method {method} is not permitted")
        norm = "/" + path.lstrip("/")
        if any(norm == p or norm.startswith(p + "/") for p in self.scope.deny_prefixes):
            raise Blocked(f"{norm} changes equipment state and is excluded from scope")
        with self._lock:
            if self.used >= self.scope.max_requests:
                raise Blocked(f"request budget of {self.scope.max_requests} is spent")
            self.used += 1

    def kill(self) -> None:
        self.killed.set()
