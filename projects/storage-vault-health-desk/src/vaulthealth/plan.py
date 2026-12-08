"""Reboot waves for patching, gated so no vault drops below one spare shard."""

from __future__ import annotations

from typing import Any

from .detect import margin
from .fleet import Fleet

MIN_SPARE_AFTER = 1
MAX_PER_VAULT = 2


def pending(f: Fleet) -> list[str]:
    return sorted(p.id for p in f.pods.values() if not p.patched and p.up)


def check(f: Fleet, pods: list[str]) -> dict[str, Any]:
    rebooting = frozenset(pods)
    checks = []
    for vault, members in sorted(f.vaults().items()):
        n = sum(p.id in rebooting for p in members)
        if not n:
            continue
        after = margin(members, rebooting)
        checks.append({"vault": vault, "rebooting": n, "spare_now": margin(members),
                       "spare_during": after, "ok": after >= MIN_SPARE_AFTER})
    return {"pods": len(pods), "checks": checks, "blocked": any(not c["ok"] for c in checks)}


def next_wave(f: Fleet) -> list[str]:
    wave: list[str] = []
    vaults = f.vaults()
    for pid in pending(f):
        vault = f.pods[pid].vault
        mine = [x for x in wave if f.pods[x].vault == vault]
        if len(mine) < MAX_PER_VAULT and margin(vaults[vault], frozenset([*mine, pid])) >= MIN_SPARE_AFTER:
            wave.append(pid)
    return wave


def apply_wave(f: Fleet, pods: list[str]) -> None:
    for pid in pods:
        f.pods[pid].patched, f.pods[pid].cve_age_days = True, 0


def waves_needed(f: Fleet) -> dict[str, Any]:
    """Waves to drain the backlog, and pods that cannot be rebooted until repairs land."""
    todo = {p: (f.pods[p].patched, f.pods[p].cve_age_days) for p in pending(f)}
    n = 0
    while wave := next_wave(f):
        apply_wave(f, wave)
        n += 1
    held = pending(f)
    for pid, (patched, age) in todo.items():
        f.pods[pid].patched, f.pods[pid].cve_age_days = patched, age
    return {"waves": n, "held": len(held),
            "held_vaults": sorted({f.pods[p].vault for p in held})}
