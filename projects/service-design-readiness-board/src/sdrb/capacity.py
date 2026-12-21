"""Capacity and cost model for the write path: how many nodes, how many shards, what it costs per month."""

from __future__ import annotations

import math


def model(
    peak_rps: float,
    write_share: float,
    node_rps: float,
    shard_write_rps: float,
    node_cost: float,
    shard_cost: float,
    growth: float = 1.0,
) -> dict:
    if min(peak_rps, node_rps, shard_write_rps) <= 0 or not 0 <= write_share <= 1:
        raise ValueError("rates must be positive and write_share between 0 and 1")
    target = peak_rps * growth
    writes = target * write_share
    nodes = max(2, math.ceil(target / (node_rps * 0.6)))
    shards = max(1, math.ceil(writes / (shard_write_rps * 0.6)))
    cost = math.fsum([nodes * node_cost, shards * shard_cost])
    return {
        "target_rps": round(target, 1),
        "write_rps": round(writes, 1),
        "service_nodes": nodes,
        "db_shards": shards,
        "monthly_cost": round(cost, 2),
        "headroom_pct": round((nodes * node_rps / target - 1) * 100),
        "note": "Nodes and shards are sized to run at 60 % of capacity at peak.",
    }
