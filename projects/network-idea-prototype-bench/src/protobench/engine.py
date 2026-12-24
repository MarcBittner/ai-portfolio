"""Facts about each circuit (graph search over the fibre) and the filter runner for a spec."""

from __future__ import annotations

import heapq
import operator
from functools import lru_cache

from .data import CIRCUITS, ON_RAMPS, TRUNKS
from .spec import Spec

OPS = {"eq": operator.eq, "gt": operator.gt, "gte": operator.ge, "lt": operator.lt, "lte": operator.le}


def _edges(circuit: str, laterals) -> list[tuple[str, str, int, str]]:
    return TRUNKS + [(circuit, hub, km, conduit) for hub, km, conduit in laterals]


def shortest_km(edges, start: str, cut: str | None = None) -> float | None:
    """Dijkstra to the nearest on-ramp with one conduit cut. None when no path is left."""
    graph: dict[str, list[tuple[int, str]]] = {}
    for a, b, km, conduit in edges:
        if conduit != cut:
            graph.setdefault(a, []).append((km, b))
            graph.setdefault(b, []).append((km, a))
    queue, seen = [(0, start)], set()
    while queue:
        dist, node = heapq.heappop(queue)
        if node in ON_RAMPS:
            return dist
        if node in seen:
            continue
        seen.add(node)
        for km, nxt in graph.get(node, []):
            heapq.heappush(queue, (dist + km, nxt))
    return None


@lru_cache(maxsize=1)
def facts() -> tuple[dict, ...]:
    out = []
    for cid, customer, segment, gbps, used, encrypted, laterals in CIRCUITS:
        edges = _edges(cid, laterals)
        cuts = sorted({e[3] for e in edges if shortest_km(edges, cid, e[3]) is None})
        out.append({
            "id": cid,
            "customer": customer,
            "segment": segment,
            "link_gbps": gbps,
            "free_gbps": round(gbps * (100 - used) / 100, 2),
            "cloud_latency_ms": round(0.6 + 0.0098 * shortest_km(edges, cid), 2),
            "has_single_point": bool(cuts),
            "cut_that_isolates": ", ".join(cuts),
            "encrypted": encrypted,
        })
    return tuple(out)


def rows_for(spec: Spec) -> list[dict]:
    out = []
    for fact in facts():
        hours = spec.volume_tb * 8000 / fact["free_gbps"] / 3600
        row = {**fact, "transfer_hours": round(hours, 2)}
        if all(OPS[f.op](row[f.field], f.value) for f in spec.filters):
            out.append(row)
    return sorted(out, key=lambda r: (r[spec.sort_by], r["id"]), reverse=spec.descending)
