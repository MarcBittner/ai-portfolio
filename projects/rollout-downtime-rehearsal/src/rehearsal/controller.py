"""The rolling-update part of the Kubernetes Deployment controller, as pure arithmetic.

tests/fixtures/controller_trace.json holds what kube-controller-manager really did; the tests
replay every recorded event through this module.
"""

import math
from dataclasses import dataclass


def resolve(value: int | str, replicas: int, round_up: bool) -> int:
    if isinstance(value, int):
        return value
    exact = int(value.rstrip("%")) * replicas / 100
    return math.ceil(exact) if round_up else math.floor(exact)


def fenceposts(surge: int | str, unavailable: int | str, replicas: int) -> tuple[int, int]:
    s = resolve(surge, replicas, True)
    u = resolve(unavailable, replicas, False)
    if s == 0 and u == 0:
        u = 1
    return s, min(u, replicas)


@dataclass
class ReplicaSet:
    spec: int = 0
    available: int = 0
    # The controller keeps these two as annotations to notice a scale in the middle of a rollout.
    desired_seen: int = 0
    max_seen: int = 0

    def scale(self, size: int, desired: int, surge: int) -> bool:
        changed = size != self.spec
        self.spec = size
        self.available = min(self.available, size)  # unready pods are deleted first
        self.desired_seen, self.max_seen = desired, desired + surge
        return changed


def _round(x: float) -> int:
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def _rescale(desired: int, surge: int, old: ReplicaSet, new: ReplicaSet) -> None:
    active = [rs for rs in (old, new) if rs.spec > 0]
    if len(active) == 1:
        active[0].scale(desired, desired, surge)
        return
    if new.spec == new.available == desired:
        old.scale(0, desired, surge)
        return
    to_add = desired + surge - old.spec - new.spec
    newer_first = to_add > 0
    active.sort(key=lambda rs: (-rs.spec, (rs is not new) if newer_first else (rs is new)))
    sizes, added = [], 0
    for rs in active:
        share = 0
        if to_add != added:
            share = _round(rs.spec * (desired + surge) / rs.max_seen) - rs.spec
            left = to_add - added
            share = min(share, left) if to_add > 0 else max(share, left)
        sizes.append(rs.spec + share)
        added += share
    sizes[0] = max(0, sizes[0] + to_add - added)
    for rs, size in zip(active, sizes, strict=True):
        rs.scale(size, desired, surge)


def step(desired: int, surge: int, unavailable: int, old: ReplicaSet, new: ReplicaSet) -> bool:
    """One pass of the controller. True when it changed a ReplicaSet."""
    if any(rs.spec > 0 and rs.desired_seen != desired for rs in (old, new)):
        _rescale(desired, surge, old, new)
        return True

    if new.spec > desired:
        return new.scale(desired, desired, surge)
    if new.spec < desired:
        room = desired + surge - old.spec - new.spec
        if room > 0:
            return new.scale(min(new.spec + room, desired), desired, surge)

    if old.spec == 0:
        return False
    floor = desired - unavailable
    removable = old.spec + new.spec - floor - (new.spec - new.available)
    if removable <= 0:
        return False
    broken = min(removable, old.spec - old.available)
    if broken > 0:
        return old.scale(old.spec - broken, desired, surge)
    spare = old.available + new.available - floor
    if spare <= 0:
        return False
    return old.scale(max(0, old.spec - spare), desired, surge)


def settle(desired: int, surge: int, unavailable: int, old: ReplicaSet, new: ReplicaSet) -> None:
    for _ in range(200):
        if not step(desired, surge, unavailable, old, new):
            return
    raise RuntimeError("controller did not settle")
