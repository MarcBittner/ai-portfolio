"""Decide which records describe one physical or virtual machine."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .records import Record

STRONG_KEYS = ("hw_id", "machine_guid", "mac")


@dataclass
class Device:
    id: str
    records: list[Record]
    hw_ids: list[str]
    ignored: dict[str, str] = field(default_factory=dict)  # key name -> value that was not trusted

    @property
    def conflict(self) -> bool:
        return len(self.hw_ids) > 1


def _shared_values(records: list[Record]) -> set[tuple[str, str]]:
    """Key values reported by two different serials: cloned images, shared docking stations."""
    seen: dict[tuple[str, str], set[str]] = defaultdict(set)
    for r in records:
        for key in STRONG_KEYS[1:]:
            if getattr(r, key) and r.hw_id:
                seen[key, getattr(r, key)].add(r.hw_id)
    return {kv for kv, serials in seen.items() if len(serials) > 1}


def resolve(records: list[Record]) -> list[Device]:
    """Join records on strong keys only. A hostname is a label people reuse, so it never joins anything."""
    shared = _shared_values(records)
    parent = list(range(len(records)))

    def root(i: int) -> int:
        while parent[i] != i:
            i = parent[i]
        return i

    first: dict[tuple[str, str], int] = {}
    for i, r in enumerate(records):
        for key in STRONG_KEYS:
            kv = (key, getattr(r, key))
            if kv[1] and kv not in shared:
                parent[root(i)] = root(first.setdefault(kv, i))

    clusters: dict[int, list[Record]] = defaultdict(list)
    for i, r in enumerate(records):
        clusters[root(i)].append(r)

    devices = []
    for members in clusters.values():
        hw_ids = sorted({r.hw_id for r in members if r.hw_id})
        ignored = {k: getattr(r, k) for r in members for k in STRONG_KEYS if (k, getattr(r, k)) in shared}
        name = hw_ids[0] if hw_ids else members[0].id
        devices.append(Device(f"dev-{name.lower()}", members, hw_ids, ignored))
    return devices


def find(devices: list[Device], args: dict[str, str]) -> list[Device]:
    """Every device an agent's argument could mean."""
    ((kind, value),) = args.items()
    attr = {"host": "hostname", "machine_guid": "machine_guid"}[kind]
    return [d for d in devices if any((getattr(r, attr) or "").lower() == value.lower() for r in d.records)]


def lease_at(device: Device, ip: str | None, at) -> Record | None:
    """The DHCP lease that puts this device on that address at that moment, if there is one."""
    for r in device.records:
        if ip and r.ip == ip and r.start and r.start <= at and (r.end is None or at < r.end):
            return r
    return None
