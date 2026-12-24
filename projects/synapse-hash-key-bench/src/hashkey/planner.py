"""The cheapest way to run one query on 60 distributions, for one set of table designs.

A step is as slow as its busiest distribution, so every cost is the GB that the busiest one handles.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import cache

import numpy as np

from .model import DISTRIBUTIONS, Design, Query

GB = 1e9
Place = tuple[str, str] | str  # (column class, type) for hashed rows, else "copy" or "anywhere"
RANK = {"BIGINT": 3, "INT": 2}


@dataclass
class Stage:
    rows: float
    width: float
    hist: dict[tuple[str, str], np.ndarray]  # rows in each distribution when hashed on that column
    fullest: dict[Place, float] = field(default_factory=dict)  # GB in the fullest one, kept once worked out


@dataclass
class Stats:
    query: Query
    classes: dict[tuple[int, str], str]  # columns that a join makes equal share a class
    types: dict[tuple[int, str], str]
    base: list[Stage]  # before filters
    stages: dict[int, Stage]  # by set of joined tables, after filters
    group_classes: set[str]
    groups: float  # result rows in the pool; 1 for a total
    group_width: float = 16
    distinct_classes: set[str] = field(default_factory=set)
    plain_groups: float = 1  # the same without the columns of COUNT(DISTINCT ...)


@dataclass
class Step:
    kind: str
    text: str
    gb: float


@dataclass
class Plan:
    read: float
    moved: float
    cost: float
    steps: list[Step] = field(default_factory=list)


def common_type(a: str, b: str) -> str:
    if a == b:
        return a
    return max(a, b, key=lambda t: RANK.get(t, 1)) if a in RANK or b in RANK else a


def busiest(stage: Stage, place: Place) -> float:
    if place == "copy":
        return stage.rows * stage.width / GB
    if place == "anywhere":
        return stage.rows * stage.width / DISTRIBUTIONS / GB
    if place not in stage.fullest:
        stage.fullest[place] = float(stage.hist[place].max()) * stage.width / GB
    return stage.fullest[place]


def plan(stats: Stats, designs: dict[str, Design], move_factor: float) -> Plan:
    q = stats.query
    n = len(q.tables)

    def column_type(i: int, column: str) -> str:
        declared = stats.types[(i, column)]
        return "BIGINT" if designs[q.tables[i]].fixed and "CHAR" in declared else declared

    @cache
    def names(mask: int) -> str:
        return " + ".join(q.tables[i] for i in range(n) if mask >> i & 1)

    best: dict[int, dict[Place, Plan]] = {}

    def offer(mask: int, place: Place, p: Plan) -> None:
        known = best.setdefault(mask, {})
        if place not in known or p.cost < known[place].cost - 1e-12:
            known[place] = p

    def extend(plans: list[Plan], steps: list[Step]) -> Plan:
        read = sum(p.read for p in plans) + sum(s.gb for s in steps if not s.kind.endswith("Move"))
        moved = sum(p.moved for p in plans) + sum(s.gb for s in steps if s.kind.endswith("Move"))
        return Plan(read, moved, read + move_factor * moved, [s for p in plans for s in p.steps] + steps)

    for i, table in enumerate(q.tables):
        design = designs[table]
        if design.kind == "HASH":
            place: Place = (stats.classes[(i, design.column)], column_type(i, design.column))
        else:
            place = "copy" if design.kind == "REPLICATE" else "anywhere"
        offer(1 << i, place, extend([], [Step("Read", f"{table}, {design.label()}", busiest(stats.base[i], place))]))

    @cache
    def move(mask: int, now: Place, to: Place) -> Step | None:
        """What it takes to bring rows from one place to another; a full copy only drops what it does not need."""
        if now in (to, "copy"):
            return None
        stage = stats.stages[mask]
        if to == "copy":
            return Step("BroadcastMove", f"{names(mask)} to all distributions", stage.rows * stage.width / GB)
        return Step("ShuffleMove", f"{names(mask)} by {to[0]}", max(busiest(stage, now), busiest(stage, to)))

    def join(a: int, b: int) -> None:
        crossing = [e for e in q.edges if (a >> e.left & 1 and b >> e.right & 1) or (b >> e.left & 1 and a >> e.right & 1)]
        if not crossing:
            return
        optional = [i for i in q.outer if (a | b) >> i & 1 and not (a >> i & 1 and q.outer[i] & ~a == 0)]
        # A left-joined table comes in alone, after the tables it hangs on, so b is the optional side.
        if optional and (len(optional) > 1 or b != 1 << optional[0] or q.outer[optional[0]] & ~a):
            return
        targets = {(stats.classes[(e.left, e.left_column)],
                    common_type(column_type(e.left, e.left_column), column_type(e.right, e.right_column))) for e in crossing}
        out = stats.stages[a | b]
        for pa, plan_a in best[a].items():
            for pb, plan_b in best[b].items():
                ways: list[tuple[list[Step | None], Place]] = []
                if pb == "copy":
                    ways.append(([], pa))
                elif pa == "copy" and not optional:
                    ways.append(([], pb))
                ways += [([move(a, pa, t), move(b, pb, t)], t) for t in targets]
                if pa != "copy":
                    ways.append(([move(b, pb, "copy")], pa))
                if pb != "copy" and not optional:
                    ways.append(([move(a, pa, "copy")], pb))
                for moves, place in ways:
                    real = [m for m in moves if m]
                    end = busiest(out, place)
                    cost = plan_a.cost + plan_b.cost + end + move_factor * sum(m.gb for m in real)
                    if place in best.get(a | b, {}) and cost >= best[a | b][place].cost - 1e-12:
                        continue
                    done = Step("Join" if real else "Join in place", f"{names(a)} with {names(b)}", end)
                    offer(a | b, place, extend([plan_a, plan_b], [*real, done]))

    full = (1 << n) - 1
    for mask in sorted(stats.stages, key=lambda m: m.bit_count()):
        a = (mask - 1) & mask
        while a:
            b = mask ^ a
            if a in best and b in best:
                join(a, b)
            a = (a - 1) & mask

    ends = []
    for place, p in best[full].items():
        steps = []
        if stats.query.aggregates and place != "copy" and not (isinstance(place, tuple) and place[0] in stats.group_classes):
            here = stats.stages[full].rows / DISTRIBUTIONS if place == "anywhere" else stats.stages[full].hist[place]
            # Equal keys sit together, so each distribution can count its own distinct keys and send one number a group.
            counted_here = isinstance(place, tuple) and stats.distinct_classes == {place[0]}
            groups = stats.plain_groups if counted_here else stats.groups
            parts = np.minimum(here, groups) * np.ones(DISTRIBUTIONS)
            arriving = float(parts.sum()) / min(DISTRIBUTIONS, max(1.0, stats.plain_groups))
            gb = max(float(parts.max()), arriving) * stats.group_width / GB
            total = not stats.group_classes or stats.plain_groups < DISTRIBUTIONS
            steps = [Step("PartitionMove" if total else "ShuffleMove", "partial totals to where each group ends", gb)]
        ends.append(extend([p], steps))
    return min(ends, key=lambda p: p.cost)
