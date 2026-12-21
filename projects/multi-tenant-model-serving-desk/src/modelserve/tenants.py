from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Tenant:
    id: str
    row_quota: int


TENANTS = {"demo-key-alpha": Tenant("tenant-alpha", 400), "demo-key-beta": Tenant("tenant-beta", 50)}


@dataclass
class Usage:
    requests: int = 0
    rows: int = 0
    errors: int = 0
    by_version: dict[str, int] = field(default_factory=lambda: defaultdict(int))


class UsageMeter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._u: dict[str, Usage] = defaultdict(Usage)

    def remaining(self, t: Tenant) -> int:
        return t.row_quota - self._u[t.id].rows

    def charge(self, t: Tenant, version: str, rows: int, errors: int = 0) -> None:
        with self._lock:
            u = self._u[t.id]
            u.requests += 1
            u.rows += rows
            u.errors += errors
            u.by_version[version] += rows

    def add_errors(self, t: Tenant, n: int) -> None:
        with self._lock:
            self._u[t.id].errors += n

    def snapshot(self, t: Tenant) -> dict:
        u = self._u[t.id]
        return {
            "tenant": t.id,
            "requests": u.requests,
            "rows": u.rows,
            "errors": u.errors,
            "by_version": dict(u.by_version),
            "row_quota": t.row_quota,
            "rows_remaining": t.row_quota - u.rows,
        }
