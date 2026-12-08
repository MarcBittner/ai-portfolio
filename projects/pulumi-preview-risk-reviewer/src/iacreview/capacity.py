"""Replica and node-pool arithmetic shared by the simulator and the reviewer."""

from __future__ import annotations

import math

UTILISATION = 0.7


def p95(values: list[float]) -> int:
    ordered = sorted(values)
    return math.ceil(ordered[int(0.95 * (len(ordered) - 1))])


def replicas_needed(intake_per_min: float, per_worker_per_min: float, growth: float = 1.0) -> int:
    return math.ceil(intake_per_min * growth / (per_worker_per_min * UTILISATION))


def pool_capacity(pool: dict, worker_mem_gib: float) -> int:
    per_node = math.floor(pool["node_mem_gib"] * pool["usable_fraction"] / worker_mem_gib)
    return per_node * pool["max_nodes"]
