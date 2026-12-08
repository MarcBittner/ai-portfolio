"""Synthetic erasure-coded fleet. A vault is 20 pods; stripe (vault, slot) puts one shard on each."""

from __future__ import annotations

import random
from dataclasses import dataclass, field

DATA, PARITY = 17, 3
PODS_PER_VAULT = DATA + PARITY
SLOTS = 60
VAULTS = 8
RACKS = 20
BATCHES = ("HD16-A", "HD16-B", "HD18-C", "HD18-D")
SLO_TARGET = 99.9
SLO_BUDGET_MIN = round(30 * 24 * 60 * (1 - SLO_TARGET / 100), 1)
PATCH_SLA_DAYS = 30


@dataclass
class Pod:
    id: str
    vault: str
    rack: str
    up: bool = True
    patched: bool = True
    cve_age_days: int = 0
    failed: set[int] = field(default_factory=set)


@dataclass
class Fleet:
    pods: dict[str, Pod]
    unavailable_min: dict[str, float]

    def batch(self, pod: str, slot: int) -> str:
        return BATCHES[(int(pod[1:3]) + slot // 15) % len(BATCHES)]

    def vaults(self) -> dict[str, list[Pod]]:
        out: dict[str, list[Pod]] = {}
        for p in self.pods.values():
            out.setdefault(p.vault, []).append(p)
        return out


def pod_id(v: int, i: int) -> str:
    return f"v{v:02d}-p{i:02d}"


def healthy(seed: int = 7) -> Fleet:
    rng = random.Random(seed)
    pods = {}
    for v in range(1, VAULTS + 1):
        for i in range(PODS_PER_VAULT):
            pid = pod_id(v, i)
            pods[pid] = Pod(pid, f"vault-{v:02d}", f"rack-{(i + v) % RACKS + 1:02d}")
    return Fleet(pods, {f"vault-{v:02d}": round(rng.uniform(0, 9), 1) for v in range(1, VAULTS + 1)})


def pods_of(f: Fleet, v: int) -> list[Pod]:
    return [f.pods[pod_id(v, i)] for i in range(PODS_PER_VAULT)]


def scatter(f: Fleet, rng: random.Random, n: int) -> None:
    """Background drive failures, at most one per (vault, slot) so they never stack into risk."""
    slots = rng.sample(range(SLOTS), n)
    for s in slots:
        rng.choice(list(f.pods.values())).failed.add(s)


def unpatched(f: Fleet, vaults: tuple[int, ...], age: int) -> None:
    for v in vaults:
        for p in pods_of(f, v):
            p.patched, p.cve_age_days = False, age


def bad_batch(f: Fleet, v: int, slot: int, shards: int) -> None:
    batch = f.batch(pod_id(v, 0), slot)
    hit = [p for p in pods_of(f, v) if f.batch(p.id, slot) == batch][:shards]
    for p in hit:
        p.failed.add(slot)
    for w in (x for x in range(1, VAULTS + 1) if x != v):
        for p in pods_of(f, w):
            s = (slot + w * 3) % SLOTS
            if f.batch(p.id, s) == batch and int(p.id[-2:]) == w:
                p.failed.add(s)


def misplace(f: Fleet, v: int, rack: str, count: int) -> None:
    for p in pods_of(f, v)[:count]:
        p.rack = rack


def rack_down(f: Fleet, rack: str, minutes: float = 38.0) -> None:
    hit: dict[str, int] = {}
    for p in f.pods.values():
        if p.rack == rack:
            p.up = False
            hit[p.vault] = hit.get(p.vault, 0) + 1
    for vault, n in hit.items():
        if n > PARITY:
            f.unavailable_min[vault] += minutes


SCENARIOS = {
    "rack-power": "Rack loses power during an expansion",
    "drive-batch": "One drive batch starts failing",
    "quiet-week": "Quiet week: routine drive failures only",
}


def scenario(name: str) -> Fleet:
    f = healthy()
    rng = random.Random(11)
    scatter(f, rng, 6)
    if name == "rack-power":
        unpatched(f, (2, 5), 41)
        misplace(f, 7, "rack-03", 4)
        rack_down(f, "rack-03")
    elif name == "drive-batch":
        unpatched(f, (4,), 12)
        bad_batch(f, 6, 22, 2)
    elif name == "quiet-week":
        unpatched(f, (1,), 6)
    else:
        raise KeyError(name)
    return f
