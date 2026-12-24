"""Replay a recorded request under a changed design.

Order is taken from the recording: a call follows every sibling that had ended when it began, and keeps the
gap it had after the last of them. With no change this gives back the recorded times exactly.
"""
from dataclasses import dataclass, field

from .traces import Span

EDGE = 0.001


@dataclass
class Plan:
    timeouts: dict[str, float] = field(default_factory=dict)
    attempts: dict[str, int] = field(default_factory=dict)
    early: set[str] = field(default_factory=set)
    models: dict[str, tuple[str, float, float]] = field(default_factory=dict)  # task: name, first token ms, tokens/s
    needs: dict[str, list[str]] = field(default_factory=dict)


@dataclass(slots=True)
class Node:
    span: Span
    start: float
    end: float
    failed: bool
    model: str
    cut: bool = False
    kids: list["Node"] = field(default_factory=list)


def _trim(node: Node, end: float) -> None:
    node.end = min(node.end, end)
    node.kids = [k for k in node.kids if k.start < end]
    for k in node.kids:
        _trim(k, end)


def replay(span: Span, plan: Plan, start: float = 0.0, swap: tuple | None = None) -> Node:
    swap = plan.models.get(span.step, swap)
    node = Node(span, start, start + span.end - span.start, span.failed, span.model)
    broken: set[str] = set()
    ends: list[float] = []
    for i, k in enumerate(span.kids):
        before = [j for j in range(i) if span.kids[j].end <= k.start + EDGE]
        gap = k.start - max((span.kids[j].end for j in before), default=span.start)
        needed = plan.needs.get(k.step, [])
        if k.step in plan.early:
            before = [j for j in before if span.kids[j].step in needed or span.kids[j].step == k.step]
        base = max((ends[j] for j in before), default=start)
        limit = plan.attempts.get(k.step)
        if (limit and k.attempt is not None and k.attempt >= limit) or broken.intersection(needed):
            broken.add(k.step)
            ends.append(base)
            continue
        kid = replay(k, plan, base + gap, swap)
        # What followed a recorded failure is in the recording. What would follow a new one is not.
        if kid.failed and not k.failed:
            broken.add(k.step)
        ends.append(kid.end)
        node.kids.append(kid)
    if span.kids:
        node.end = max(ends) + span.end - max(k.end for k in span.kids)
    elif swap and span.model:
        node.model = swap[0]
        if not span.failed:
            node.end = start + swap[1] + span.tokens_out / swap[2] * 1000
    node.failed = span.failed or bool(broken)
    cap = plan.timeouts.get(span.step)
    if cap is not None and node.end - start > cap:
        _trim(node, start + cap)
        node.failed = node.cut = True
    return node


def critical_path(node: Node) -> list[tuple[str, float, float, bool]]:
    """(step, from, to, part of a failed call) pieces that together make up exactly the time the reader waited."""
    pieces: list[tuple[str, float, float, bool]] = []

    def walk(n: Node, end: float, failed: bool) -> None:
        failed = failed or (n.failed and n is not node)
        t = end
        for k in sorted(n.kids, key=lambda k: k.end, reverse=True):
            if k.start >= t:
                continue
            k_end = min(k.end, t)
            if t > k_end:
                pieces.append((n.span.step, k_end, t, failed))
            walk(k, k_end, failed)
            t = k.start
        if t > n.start:
            pieces.append((n.span.step, n.start, t, failed))

    walk(node, node.end, False)
    return pieces[::-1]


def nodes(node: Node):
    yield node
    for k in node.kids:
        yield from nodes(k)
