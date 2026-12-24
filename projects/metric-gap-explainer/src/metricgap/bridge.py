"""Splits the gap between two reports into what each difference in their SQL is worth.

Every mixture of the two definitions is run on the data. A difference's share is the average change it makes over
all orders in which the differences could be switched (its Shapley value), so no share depends on which one was
looked at first, and the shares add up to the whole gap.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from math import factorial
from time import monotonic

from .engine import Engine, Measure
from .sqlmodel import Query, Unsupported, align

MOST = 8
SECONDS = 12.0


@dataclass(frozen=True)
class Part:
    """One place in a query: ('spend', 'where', 'status'), ('main', 'join', 'coverage', 'on') and so on."""

    path: tuple[str, ...]

    def get(self, q: Query):
        node, kind, *rest = self.path
        if kind == "cte":
            return q.ctes.get(node)
        n = q.node(node)
        if kind == "where":
            return n.where.get(rest[0])
        if kind == "select":
            return n.select.get(rest[0])
        if kind == "group":
            return n.group
        if kind == "from":
            return (n.base, tuple((j.relation, j.kind, j.on) for j in n.joins))
        join = next((j for j in n.joins if j.relation == rest[0]), None)
        return join and (getattr(join, rest[1]) if len(rest) > 1 else join)

    def put(self, q: Query, other: Query) -> None:
        """Copies this part from other into q."""
        node, kind, *rest = self.path
        value = self.get(other)
        if kind == "cte":
            q.ctes.pop(node, None)
            if value is not None:
                q.ctes[node] = other.clone().ctes[node]
                order = [n for n in other.ctes if n in q.ctes]
                q.ctes = {n: q.ctes[n] for n in [*order, *(n for n in q.ctes if n not in order)]}
            return
        n = q.node(node)
        if kind in ("where", "select"):
            table = getattr(n, kind)
            table.pop(rest[0], None)
            if value is not None:
                table[rest[0]] = value
            if kind == "where":
                n.where = dict(sorted(table.items()))
            else:
                order = [c for c in other.node(node).select if c in table]
                n.select = {c: table[c] for c in [*order, *(c for c in table if c not in order)]}
        elif kind == "group":
            n.group = value
        elif kind == "from":
            copy = other.clone().node(node)
            n.base, n.joins = copy.base, copy.joins
        elif len(rest) > 1:
            setattr(next(j for j in n.joins if j.relation == rest[0]), rest[1], value)
        else:
            n.joins = [j for j in n.joins if j.relation != rest[0]]
            if value is not None:
                theirs = other.clone().node(node).joins
                position = [j.relation for j in theirs].index(rest[0])
                n.joins.insert(position, theirs[position])

    @property
    def key(self) -> str:
        return ".".join(self.path if self.path[0] != "main" else self.path[1:])


@dataclass(frozen=True)
class Difference:
    parts: tuple[Part, ...]

    @property
    def key(self) -> str:
        return self.parts[0].key

    def apply(self, q: Query, other: Query) -> None:
        for p in sorted(self.parts, key=lambda p: p.path[1] != "cte"):
            p.put(q, other)


@dataclass(frozen=True)
class Step:
    key: str
    difference: Difference
    total: float
    plans: dict[str, float]


@dataclass(frozen=True)
class Bridge:
    start: Measure
    end: Measure
    steps: list[Step]


def differences(a: Query, b: Query) -> list[Difference]:
    b = align(b, a)
    parts: list[Part] = []
    both = [n for n, _ in a.nodes() if n == "main" or n in b.ctes]
    for name in [*a.ctes, *(n for n in b.ctes if n not in a.ctes)]:
        if name not in both:
            parts.append(Part((name, "cte")))
    for name in both:
        parts += _node_parts(name, a, b)
    changed = [p for p in parts if p.get(a) != p.get(b)]
    return _group(changed, a, b)


def _node_parts(name: str, a: Query, b: Query) -> list[Part]:
    x, y = a.node(name), b.node(name)
    parts = [Part((name, "where", k)) for k in sorted({*x.where, *y.where})]
    here, there = [j.relation for j in x.joins], [j.relation for j in y.joins]
    shared = [r for r in here if r in there]
    if x.base != y.base or shared != [r for r in there if r in here]:
        parts.append(Part((name, "from")))
    else:
        for r in dict.fromkeys([*here, *there]):
            parts += [Part((name, "join", r, "kind")), Part((name, "join", r, "on"))] if r in shared else [Part((name, "join", r))]
    parts += [Part((name, "select", c)) for c in dict.fromkeys([*x.select, *y.select])]
    return [*parts, Part((name, "group"))]


def _group(parts: list[Part], a: Query, b: Query) -> list[Difference]:
    """Joins parts that make no sense alone: a filter on a table only one report reads, or one filter in two places."""
    root = {p: p for p in parts}

    def find(p):
        while root[p] is not p:
            p = root[p]
        return p

    def words(p):
        return f"{p.get(a)} {p.get(b)}"

    for p in parts:
        for q in parts:
            if p is q:
                continue
            brings = p.path[0] if p.path[1] == "cte" else p.path[2] if p.path[1] == "join" and len(p.path) == 3 else None
            if brings and (re.search(rf"\b{brings}\b", words(q)) and (p.path[1] == "cte" or p.path[0] == q.path[0])):
                root[find(q)] = find(p)
            if p.path[1] == "from" and p.path[0] == q.path[0]:
                root[find(q)] = find(p)
            if p.path[1] == q.path[1] == "where" and _bare(p, a) == _bare(q, a) and _bare(p, b) == _bare(q, b):
                root[find(q)] = find(p)
            if p.path[1] == "select" and p.path[0] != "main" and re.search(rf"\b{p.path[0]}\.{p.path[2]}\b", words(q)):
                root[find(q)] = find(p)
            if p.path[1] == "group" and p.path[0] == q.path[0] and q.path[1] == "select":
                root[find(q)] = find(p)
    groups: dict[Part, list[Part]] = {}
    for p in parts:
        groups.setdefault(find(p), []).append(p)
    return sorted((Difference(tuple(sorted(g, key=lambda p: p.path))) for g in groups.values()), key=lambda d: d.key)


def _bare(p: Part, q: Query):
    """A filter without its table names, to see that funded.wallet and spend.wallet ask the same thing."""
    value = p.get(q)
    return None if value is None else tuple(re.sub(r"\b\w+\.(\w+)", r"\1", c) for c in value)


def mix(a: Query, b: Query, chosen) -> Query:
    q = a.clone()
    for d in chosen:
        d.apply(q, b)
    return q


def explain(a: Query, b: Query, engine: Engine, seconds: float = SECONDS) -> Bridge:
    found = differences(a, b)
    if len(found) > MOST:
        raise Unsupported(f"These two differ in {len(found)} places. This desk can price at most {MOST} at once.")
    b = align(b, a)
    n = len(found)
    until = monotonic() + seconds

    def measured(q: Query) -> Measure:
        if monotonic() > until:
            raise Unsupported(f"Comparing the two takes longer than {seconds:g} seconds, so it was stopped.")
        return engine.measure(q)

    start, end = measured(a), measured(b)
    values = [measured(mix(a, b, [d for i, d in enumerate(found) if mask >> i & 1])) if 0 < mask < 2**n - 1
              else (end if mask else start) for mask in range(2**n)]
    plans = [p for p in start.plans if all(p in v.plans for v in values)]
    steps = []
    for i, d in enumerate(found):
        total, per_plan = 0.0, dict.fromkeys(plans, 0.0)
        for mask in range(2**n):
            if mask >> i & 1:
                continue
            size = mask.bit_count()
            weight = factorial(size) * factorial(n - size - 1) / factorial(n)
            low, high = values[mask], values[mask | 1 << i]
            total += weight * (high.total - low.total)
            for p in plans:
                per_plan[p] += weight * (high.plans[p] - low.plans[p])
        steps.append(Step(d.key, d, total, per_plan))
    return Bridge(start, end, steps)
