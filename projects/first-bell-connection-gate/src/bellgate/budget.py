"""The sum no single file shows: what every client may open at once, against what the database has."""
from __future__ import annotations

import math
from dataclasses import dataclass

from .files import RESERVED, Repo


def share(value: str | int, count: int, up: bool) -> int:
    """maxSurge rounds up, maxUnavailable rounds down."""
    if isinstance(value, int):
        return value
    part = count * int(value[:-1])
    return math.ceil(part / 100) if up else part // 100


@dataclass
class Row:
    name: str
    how: str
    pods: int
    per_pod: int
    connections: int
    via: str | None = None
    rollout: int = 0


@dataclass
class Ledger:
    limit: int
    reserved: int
    other: int
    usable: int
    rows: list[Row]

    @property
    def ceiling(self) -> int:
        return sum(r.connections for r in self.rows)

    @property
    def free(self) -> int:
        return self.usable - self.ceiling

    @property
    def rollout_extra(self) -> int:
        return max((r.rollout for r in self.rows), default=0)

    @property
    def rollout_service(self) -> str | None:
        return next((r.name for r in self.rows if r.rollout and r.rollout == self.rollout_extra), None)

    def row(self, name: str) -> Row:
        return next(r for r in self.rows if r.name == name)


def pairs(repo: Repo, pooler: str) -> set[tuple[str, str]]:
    return {(s.user, s.dbname) for s in repo.services if s.via == pooler}


def through_pool(repo: Repo, service) -> bool:
    """In session mode each client keeps a server connection, so it counts as a direct one."""
    p = repo.pooler(service.via)
    return p is not None and p.mode != "session"


def ledger(repo: Repo) -> Ledger:
    rows = []
    for s in repo.services:
        if s.kind == "cronjob" and not s.fires:
            continue
        pooled = through_pool(repo, s)
        n = s.max_pods
        opened = 0 if pooled else n * s.per_pod
        extra = 0 if pooled or s.kind == "cronjob" else share(s.surge, n, True) * s.per_pod
        how = "scheduled job" if s.kind == "cronjob" else "autoscaler at its maximum" if s.hpa else "fixed size"
        rows.append(Row(s.name, how, n, s.per_pod, opened, s.via if pooled else None, extra))
    for p in repo.poolers:
        users = len(pairs(repo, p.name))
        if users and p.mode != "session":
            size = users * p.pool_size
            rows.append(Row(p.name, "connection pooler", p.replicas, size, p.replicas * size, None,
                            share(p.surge, p.replicas, True) * size))
    return Ledger(repo.db.max_connections, RESERVED, repo.db.other, repo.db.usable, rows)
