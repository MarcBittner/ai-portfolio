"""Scope guard, check budget and kill switch. Enforced in code, below the model: a planner that is
misled or prompt-injected still cannot make a tool leave the authorised namespace or write."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field

from authz_review.target import NAMESPACE


class Blocked(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Killed(Blocked):
    pass


@dataclass
class Scope:
    namespaces: tuple[str, ...] = (NAMESPACE,)
    ops: tuple[str, ...] = ("read_schema", "read_relationships", "check")
    max_checks: int = 300


@dataclass
class Guard:
    scope: Scope = field(default_factory=Scope)
    used: int = 0
    killed: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def allow(self, namespace: str, op: str) -> None:
        if self.killed.is_set():
            raise Killed("kill switch is on")
        if namespace not in self.scope.namespaces:
            raise Blocked(f"namespace {namespace} is outside the authorised scope {list(self.scope.namespaces)}")
        if op not in self.scope.ops:
            raise Blocked(f"operation {op} is not permitted: this reviewer is read-only")
        with self._lock:
            if self.used >= self.scope.max_checks:
                raise Blocked(f"call budget of {self.scope.max_checks} is spent")
            self.used += 1

    def kill(self) -> None:
        self.killed.set()
