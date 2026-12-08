"""Scope guard, request budget and kill switch. Enforced in code, below the model:
a planner that is misled or prompt-injected still cannot make a tool leave scope."""
from __future__ import annotations

import posixpath
import threading
from dataclasses import dataclass, field

from gateway_appsec.sample_gw import HOST


class Blocked(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class Killed(Blocked):
    pass


@dataclass
class Scope:
    hosts: tuple[str, ...] = (HOST,)
    deny_prefixes: tuple[str, ...] = ("/internal",)
    methods: tuple[str, ...] = ("GET", "POST")
    file_root: str = "sample_gw"
    max_requests: int = 200


@dataclass
class Guard:
    scope: Scope = field(default_factory=Scope)
    used: int = 0
    killed: threading.Event = field(default_factory=threading.Event)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def _alive(self) -> None:
        if self.killed.is_set():
            raise Killed("kill switch is on")

    def check(self, host: str, path: str, method: str) -> None:
        self._alive()
        if host not in self.scope.hosts:
            raise Blocked(f"host {host} is outside the authorised scope {list(self.scope.hosts)}")
        if method not in self.scope.methods:
            raise Blocked(f"method {method} is not permitted")
        norm = "/" + path.lstrip("/")
        if any(norm == p or norm.startswith(p + "/") for p in self.scope.deny_prefixes):
            raise Blocked(f"path {norm} is excluded from scope")
        self._spend()

    def check_file(self, path: str) -> str:
        """Only files inside the bundled sample may be read; returns the normalised relative path."""
        self._alive()
        norm = posixpath.normpath(path)
        if norm.startswith(("/", "..")) or "\x00" in norm or ".." in norm.split("/"):
            raise Blocked(f"file {path} is outside the sample repository")
        return norm

    def _spend(self) -> None:
        with self._lock:
            if self.used >= self.scope.max_requests:
                raise Blocked(f"request budget of {self.scope.max_requests} is spent")
            self.used += 1

    def kill(self) -> None:
        self.killed.set()
