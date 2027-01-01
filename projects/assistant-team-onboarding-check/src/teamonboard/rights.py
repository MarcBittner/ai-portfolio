"""What each person can really do: workspace default, roles held directly and through groups, then lockdown."""
from collections import defaultdict

from .world import World


def roles_of(world: World) -> dict[str, set[str]]:
    held = defaultdict(set)
    for pid, person in world.people.items():
        held[pid].update(person.direct_roles)
    for group in world.groups.values():
        for pid in group.members:
            held[pid].update(group.roles)
    return held


def _resolve(world: World, roles: set[str]) -> frozenset[str]:
    ordinary = [world.roles[r] for r in roles if not world.roles[r].lockdown]
    on = set()
    for cap in world.capabilities:
        said = [role.perms.get(cap) for role in ordinary]
        # Any grant wins; a role left on default (None) grants what the workspace setting grants.
        if True in said or (world.workspace.get(cap, False) and (not said or None in said)):
            on.add(cap)
    for r in roles:
        if world.roles[r].lockdown:
            on -= set(world.roles[r].blocks)
    return frozenset(on)


def all_rights(world: World) -> dict[str, frozenset[str]]:
    held, seen = roles_of(world), {}
    out = {}
    for pid in world.people:
        key = frozenset(held[pid])
        if key not in seen:
            seen[key] = _resolve(world, key)
        out[pid] = seen[key]
    return out


def effective(world: World, pid: str) -> frozenset[str]:
    return _resolve(world, roles_of(world)[pid])


def locked(world: World, cap: str) -> set[str]:
    held = roles_of(world)
    return {p for p in world.people for r in held[p] if world.roles[r].lockdown and cap in world.roles[r].blocks}
