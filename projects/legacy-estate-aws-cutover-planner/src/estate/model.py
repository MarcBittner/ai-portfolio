"""Inventory parsing and the cutover wave order."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter

ROLES = {"web", "app", "db", "cache", "batch", "jenkins", "monitoring", "bigdata", "warehouse", "ml", "file", "other"}
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,40}$")
MAX_HOSTS = 40


class EstateError(ValueError):
    pass


@dataclass
class Host:
    id: str
    os: str
    role: str
    notes: str = ""
    ports: list[int] = field(default_factory=list)
    depends_on: list[str] = field(default_factory=list)
    data_gb: int = 0
    engine: str = ""


@dataclass
class Estate:
    name: str
    hosts: list[Host]

    @classmethod
    def parse(cls, doc: object) -> Estate:
        if not isinstance(doc, dict) or not isinstance(doc.get("hosts"), list) or not doc["hosts"]:
            raise EstateError("estate must be an object with a non-empty 'hosts' list")
        if len(doc["hosts"]) > MAX_HOSTS:
            raise EstateError(f"at most {MAX_HOSTS} hosts")
        hosts, seen = [], set()
        for raw in doc["hosts"]:
            if not isinstance(raw, dict):
                raise EstateError("each host must be an object")
            hid = str(raw.get("id", ""))
            if not ID_RE.match(hid):
                raise EstateError(f"bad host id {hid!r}: lowercase letters, digits, dashes")
            if hid in seen:
                raise EstateError(f"duplicate host id {hid!r}")
            seen.add(hid)
            role = str(raw.get("role", "other"))
            if role not in ROLES:
                raise EstateError(f"host {hid}: role must be one of {sorted(ROLES)}")
            ports = raw.get("ports", [])
            if not isinstance(ports, list) or not all(isinstance(p, int) and 0 < p < 65536 for p in ports):
                raise EstateError(f"host {hid}: ports must be integers 1-65535")
            gb = raw.get("data_gb", 0)
            if not isinstance(gb, int) or not 0 <= gb <= 1_000_000:
                raise EstateError(f"host {hid}: data_gb must be an integer 0-1000000")
            hosts.append(Host(hid, str(raw.get("os", "linux"))[:40], role, str(raw.get("notes", ""))[:300],
                              ports, [str(d) for d in raw.get("depends_on", [])], gb,
                              str(raw.get("engine", "")).lower()[:20]))
        for h in hosts:
            for d in h.depends_on:
                if d not in seen:
                    raise EstateError(f"host {h.id} depends on unknown host {d!r}")
        est = cls(str(doc.get("name", "estate"))[:60], hosts)
        est.waves()
        return est

    def waves(self) -> list[list[str]]:
        ts = TopologicalSorter({h.id: set(h.depends_on) for h in self.hosts})
        try:
            ts.prepare()
        except CycleError as exc:
            raise EstateError(f"dependency cycle: {' -> '.join(exc.args[1])}") from exc
        out = []
        while ts.is_active():
            ready = sorted(ts.get_ready())
            out.append(ready)
            ts.done(*ready)
        return out

    def host(self, hid: str) -> Host:
        return next(h for h in self.hosts if h.id == hid)
