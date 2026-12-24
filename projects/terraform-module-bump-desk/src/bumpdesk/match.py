"""Finds which deleted address and which created address are the same live object."""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from .knowledge import kind_of
from .plan import Change, Plan, PlanError

PROVEN, CHOSEN = "proven", "chosen"
MAX_COMPARISONS = 10_000


@dataclass(frozen=True, eq=False)
class Move:
    source: Change
    target: Change
    how: str
    why: str


@dataclass
class Match:
    moves: list[Move] = field(default_factory=list)
    open: dict[Change, list[Change]] = field(default_factory=dict)
    gone: list[Change] = field(default_factory=list)
    created: list[Change] = field(default_factory=list)


@dataclass(frozen=True)
class Diff:
    attribute: str
    before: Any
    after: Any
    forces: bool


def match(plan: Plan, chosen: dict[str, str] | None = None) -> Match:
    """`chosen` maps a created address to the deleted address a person picked for it."""
    sources, targets = plan.by_action("delete"), plan.by_action("create")
    moves: list[Move] = []
    per_type = Counter(s.type for s in sources)
    if sum(per_type[t.type] for t in targets) > MAX_COMPARISONS:
        raise PlanError("One unit deletes and creates too many objects of the same type to compare. Split the plan.")

    def free(changes: list[Change], side: str) -> list[Change]:
        used = {getattr(m, side) for m in moves}
        return [c for c in changes if c not in used]

    def prove() -> None:
        while True:
            found = []
            settled = {m.target.address: m.source for m in moves}
            open_sources, open_targets = free(sources, "source"), free(targets, "target")
            for target in open_targets:
                proofs = {
                    s: why for s in open_sources
                    if _alike(s, target) and (why := _evidence(plan, s, target, settled))
                }
                if len(proofs) != 1:
                    continue
                source, why = next(iter(proofs.items()))
                rivals = [
                    t for t in open_targets
                    if t is not target and _alike(source, t) and _evidence(plan, source, t, settled)
                ]
                if not rivals:
                    found.append(Move(source, target, PROVEN, why))
            if not found:
                return
            moves.extend(found)

    prove()
    for address, picked in (chosen or {}).items():
        settled = {m.target.address: m.source for m in moves}
        target = next((t for t in free(targets, "target") if t.address == address), None)
        source = next((s for s in free(sources, "source") if s.address == picked), None)
        if target and source and _alike(source, target) and _evidence(plan, source, target, settled) is not False:
            moves.append(Move(source, target, CHOSEN, "picked by a person"))
    prove()

    settled = {m.target.address: m.source for m in moves}
    open_sources = free(sources, "source")
    result = Match(moves=sorted(moves, key=lambda m: m.target.address))
    for target in free(targets, "target"):
        options = [
            s for s in open_sources
            if _alike(s, target) and _evidence(plan, s, target, settled) is not False
        ]
        if options:
            result.open[target] = options
        else:
            result.created.append(target)
    asked = {s for options in result.open.values() for s in options}
    result.gone = [s for s in open_sources if s not in asked]
    return result


def _alike(source: Change, target: Change) -> bool:
    return source.type == target.type and source.provider == target.provider


def _evidence(plan: Plan, source: Change, target: Change, settled: dict[str, Change]) -> str | bool | None:
    """A sentence when it is the same object, False when it cannot be, None when nothing says either."""
    kind = kind_of(source.type)
    known = [(k, source.before.get(k), target.after.get(k)) for k in (*kind.names, *kind.within)
             if not target.unknown.get(k)]
    if any(a != b for _, a, b in known):
        return False
    proof = None
    if kind.names and {k for k, _, b in known if b is not None} >= set(kind.names):
        proof = "same " + " and ".join(f"{k} {target.shown(k, target.after[k])}" for k in kind.names)

    for attribute in plan.attributes(target):
        if not target.unknown.get(attribute):
            continue
        handles = _points_at(plan, target, attribute, settled)
        value = source.before.get(attribute)
        if handles is None or not isinstance(value, str):
            continue
        if value in handles:
            proof = proof or f"its {attribute} is {source.shown(attribute, value)}, which moves to the address it refers to"
        elif attribute in kind.forces:
            return False
    for user, attribute in plan.linked_from.get(target.address, []):
        live = settled.get(user.address)
        if live is None:
            continue
        value = live.before.get(attribute)
        if value in source.handles:
            proof = proof or f"{live.address} uses it as {attribute} ({live.shown(attribute, value)})"
        elif isinstance(value, str) and user.unknown.get(attribute):
            return False
    return proof


def _points_at(plan: Plan, change: Change, attribute: str, settled: dict[str, Change]) -> set[str] | None:
    """The live values behind a reference, once the resource it refers to is settled."""
    address = plan.links.get((change.address, attribute))
    if address in settled:
        return settled[address].handles
    other = plan.by_address.get(address or "")
    return other.handles if other and other.action in ("no-op", "update") else None


def predict(plan: Plan, move: Move, moves: list[Move]) -> list[Diff]:
    """What Terraform would still change on this object after the move."""
    kind = kind_of(move.source.type)
    settled = {m.target.address: m.source for m in moves}
    out = []
    for attribute in sorted(set(move.target.after) | set(move.target.unknown)):
        if attribute == "tags_all":
            continue
        before, after = move.source.before.get(attribute), move.target.after.get(attribute)
        unknown = move.target.unknown.get(attribute)
        if unknown is True:
            handles = _points_at(plan, move.target, attribute, settled)
            if handles is None or not isinstance(before, str) or _mentions(before, handles):
                continue
            after = "another " + plan.links[(move.target.address, attribute)]
        elif not differs(before, after, unknown):
            continue
        elif after in (None, []) and before in (0, False, kind.defaults.get(attribute)):
            continue  # an argument nobody sets, whose state holds the provider's own default
        out.append(Diff(attribute, before, after, attribute in kind.forces))
    return out


def _mentions(value: str, handles: set[str]) -> bool:
    return value in handles or (value[:1] in ("{", "[") and any(h in value for h in handles))


def differs(before: Any, after: Any, unknown: Any = None) -> bool:
    if unknown is True:
        return False
    before, after = _plain(before), _plain(after)
    if isinstance(before, dict) and isinstance(after, dict):
        masks = unknown if isinstance(unknown, dict) else {}
        return any(differs(before.get(k), after.get(k), masks.get(k)) for k in {*before, *after})
    if isinstance(before, list) and isinstance(after, list):
        if len(before) != len(after):
            return True
        masks = unknown if isinstance(unknown, list) else []
        masks = masks + [None] * (len(after) - len(masks))
        return any(differs(b, a, m) for b, a, m in zip(before, after, masks, strict=False))
    return before != after


def _plain(value: Any) -> Any:
    if isinstance(value, str) and value[:1] in "{[" and value:
        try:
            return json.loads(value)
        except ValueError:
            return value
    # The provider stores an unset string, list or map as null or as empty, depending on the resource.
    return None if value in ("", [], {}) else value
