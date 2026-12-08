"""A small relationship-based check engine with the semantics of a SpiceDB Check: direct grants,
wildcards, usersets (group#member), arrows, exclusion, intersection, expiring grants and cycle detection.
The reviewer only ever calls `check` and `expand_subjects`, so every finding is a reproducible query."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from authz_review.schema import Definition

TUPLE = re.compile(
    r"^(?P<rt>\w+):(?P<rid>[\w-]+)#(?P<rel>\w+)@(?P<st>\w+):(?P<sid>[\w*-]+)(?:#(?P<srel>\w+))?"
    r"(?:\[expires=(?P<exp>\d+)\])?$"
)


@dataclass(frozen=True)
class Tuple:
    rtype: str
    rid: str
    relation: str
    stype: str
    sid: str
    srel: str | None = None
    expires: int | None = None

    def __str__(self) -> str:
        s = f"{self.rtype}:{self.rid}#{self.relation}@{self.stype}:{self.sid}"
        s += f"#{self.srel}" if self.srel else ""
        return s + (f"[expires={self.expires}]" if self.expires is not None else "")


def parse_tuple(text: str) -> Tuple:
    m = TUPLE.match(text.strip())
    if not m:
        raise ValueError(f"bad relationship: {text}")
    return Tuple(m["rt"], m["rid"], m["rel"], m["st"], m["sid"], m["srel"], int(m["exp"]) if m["exp"] else None)


@dataclass
class Result:
    allowed: bool
    proof: list[str] = field(default_factory=list)
    cycle: bool = False


class Store:
    def __init__(self, defs: dict[str, Definition], tuples: list[Tuple]):
        self.defs = defs
        self.tuples = list(tuples)

    def on(self, rtype: str, rid: str, relation: str) -> list[Tuple]:
        return [t for t in self.tuples if (t.rtype, t.rid, t.relation) == (rtype, rid, relation)]

    def resources(self, rtype: str) -> list[str]:
        return sorted({t.rid for t in self.tuples if t.rtype == rtype})


def check(store: Store, resource: str, permission: str, subject: str, at: int = 0) -> Result:
    rtype, rid = resource.split(":", 1)
    stype, sid = subject.split(":", 1)
    cycle = [False]

    def has(rt: str, ri: str, name: str, seen: frozenset) -> tuple[bool, list[str]]:
        key = (rt, ri, name)
        if key in seen:
            cycle[0] = True
            return False, []
        seen = seen | {key}
        d = store.defs.get(rt)
        if d is None:
            return False, []
        if name in d.permissions:
            return ev(d.permissions[name].expr, rt, ri, seen, f"{rt}:{ri}#{name}")
        if name in d.relations:
            return rel(rt, ri, name, seen)
        return False, []

    def rel(rt: str, ri: str, name: str, seen: frozenset) -> tuple[bool, list[str]]:
        for t in store.on(rt, ri, name):
            if t.expires is not None and at > t.expires:
                continue
            if t.stype == stype and t.srel is None and (t.sid == sid or t.sid == "*"):
                how = "wildcard" if t.sid == "*" else "direct"
                return True, [f"{rt}:{ri}#{name} <- {how} {t}"]
            if t.srel:
                ok, pr = has(t.stype, t.sid, t.srel, seen)
                if ok:
                    return True, [f"{rt}:{ri}#{name} <- {t.stype}:{t.sid}#{t.srel}", *pr]
        return False, []

    def ev(node: tuple, rt: str, ri: str, seen: frozenset, label: str) -> tuple[bool, list[str]]:
        op = node[0]
        if op == "ref":
            ok, pr = has(rt, ri, node[1], seen)
            return ok, ([label, *pr] if ok else [])
        if op == "arrow":
            for t in store.on(rt, ri, node[1]):
                ok, pr = has(t.stype, t.sid, node[2], seen)
                if ok:
                    return True, [label + f" via {node[1]}->{node[2]} ({t.stype}:{t.sid})", *pr]
            return False, []
        lok, lp = ev(node[1], rt, ri, seen, label)
        if op == "+":
            if lok:
                return True, lp
            return ev(node[2], rt, ri, seen, label)
        rok, rp = ev(node[2], rt, ri, seen, label)
        if op == "&":
            return (lok and rok), (lp + rp[1:] if lok and rok else [])
        return (lok and not rok), (lp + ["(not excluded)"] if lok and not rok else [])

    ok, proof = has(rtype, rid, permission, frozenset())
    return Result(ok, proof, cycle[0])


def expand_subjects(store: Store, rtype: str, rid: str, relation: str, depth: int = 0, seen=None) -> set[str]:
    """Concrete subjects reachable through a relation, following group#member usersets."""
    seen = seen if seen is not None else set()
    if (rtype, rid, relation) in seen or depth > 8:
        return set()
    seen.add((rtype, rid, relation))
    out: set[str] = set()
    for t in store.on(rtype, rid, relation):
        if t.srel:
            out |= expand_subjects(store, t.stype, t.sid, t.srel, depth + 1, seen)
        else:
            out.add(f"{t.stype}:{t.sid}")
    return out


def patched(
    store: Store, schema_text: str, drop: list[str], add: list[str], replace_lines: list[tuple[str, str]]
) -> Store:
    from authz_review.schema import parse_schema

    text = schema_text
    for old, new in replace_lines:
        text = text.replace(old, new)
    gone = set(drop)
    kept = [t for t in store.tuples if str(t) not in gone]
    return Store(parse_schema(text), kept + [parse_tuple(a) for a in add])
