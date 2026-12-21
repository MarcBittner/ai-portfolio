"""Scope guard and request budget for the API assessment.

The only target allowed is the in-process simulator. Every request goes through the guard, which checks the
host, method, route allowlist, budget and kill switch before the simulated handler is called.
"""

from __future__ import annotations

from typing import Any

from . import target as target_mod

HOST = "fleet-target.internal"
ALLOWED_METHODS = {"GET", "POST"}
DEFAULT_BUDGET = 80


class Refused(Exception):
    pass


class Guard:
    def __init__(self, budget: int = DEFAULT_BUDGET) -> None:
        self.budget = budget
        self.requests = 0
        self.stopped = False
        self.trace: list[dict[str, Any]] = []

    def check(self, method: str, path: str, host: str | None = None) -> None:
        if self.stopped:
            raise Refused("kill switch is on: no further requests are sent")
        if host not in (None, "", HOST):
            raise Refused(f"host {host!r} is outside the assessment scope ({HOST} only)")
        if method.upper() not in ALLOWED_METHODS:
            raise Refused(f"method {method!r} is not on the allowed list")
        plain = path.split("?", 1)[0]
        if not target_mod.route_matches(method, plain):
            raise Refused(f"{plain!r} is not a route in the bundled fleet target")
        if self.requests >= self.budget:
            raise Refused(f"request budget of {self.budget} exhausted")

    def call(self, target: target_mod.Target, method: str, path: str, headers: dict[str, str] | None = None,
             body: Any = None, host: str | None = None) -> dict[str, Any]:
        self.check(method, path, host)
        self.requests += 1
        resp = target.handle(method, path, headers=headers, body=body)
        self.trace.append({"n": self.requests, "method": method.upper(), "path": path.split("?", 1)[0],
                           "status": resp["status"]})
        return resp

    def count_for(self, method: str, path: str) -> int:
        plain = path.split("?", 1)[0]
        return sum(1 for t in self.trace if t["method"] == method.upper() and t["path"] == plain)


def scope_probe(method: str, path: str, host: str | None, target: target_mod.Target) -> dict[str, Any]:
    """Answer whether a single request would be allowed, and run it on the simulator when it is."""
    guard = Guard()
    try:
        guard.check(method, path, host)
    except Refused as e:
        return {"allowed": False, "reason": str(e), "method": method.upper(), "path": path, "host": host}
    target_local = target
    token = "tok-alpha" if path.startswith(("/voyages", "/vessels", "/commands")) else None
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    resp = guard.call(target_local, method, path, headers=headers, host=host)
    return {"allowed": True, "reason": "route is in the assessment scope", "method": method.upper(),
            "path": path, "host": host or HOST, "status": resp["status"]}
