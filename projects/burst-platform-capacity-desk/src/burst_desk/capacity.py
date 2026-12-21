"""Burst model for one payment path: API pods (EKS) -> Redis -> CockroachDB -> Kafka (MSK) -> Temporal.

Each stage is an M/M/c-style server pool: utilisation = arrival / capacity, p99 latency grows as
base / (1 - utilisation). Numbers are synthetic but internally consistent.
"""
from __future__ import annotations

import math
from copy import deepcopy

BASELINE_RPS = 900
SATURATED = 0.85
TARGET = 0.70

PLATFORM = {
    "eks": {"label": "EKS API pods", "nodes": 14, "pods_per_node": 8, "rps_per_pod": 40, "base_ms": 12, "max_nodes": 40},
    "redis": {"label": "ElastiCache Redis", "shards": 3, "rps_per_shard": 4200, "base_ms": 1.2, "hit": 0.94,
              "max_shards": 12, "mem_gb_per_shard": 13, "working_set_gb": 31},
    "crdb": {"label": "CockroachDB ledger", "nodes": 6, "writes_per_node": 700, "base_ms": 9, "max_nodes": 21,
             "hot_key_share": 0.46, "key": "sequential ledger_id"},
    "kafka": {"label": "MSK topic payments.settled", "partitions": 12, "msgs_per_partition": 330, "base_ms": 6,
              "consumers": 8, "consumer_msgs": 300, "max_partitions": 96},
    "temporal": {"label": "Temporal settlement workers", "workers": 20, "wf_per_worker": 140, "base_ms": 40,
                 "max_workers": 80},
}

# share of incoming requests that reach each stage
FANOUT = {"eks": 1.0, "redis": 1.0, "crdb": 0.62, "kafka": 0.62, "temporal": 0.62}


def capacity(stage: str, cfg: dict) -> float:
    s = cfg[stage]
    if stage == "eks":
        return s["nodes"] * s["pods_per_node"] * s["rps_per_pod"]
    if stage == "redis":
        return s["shards"] * s["rps_per_shard"]
    if stage == "crdb":
        usable = s["nodes"] * s["writes_per_node"]
        hot = s["hot_key_share"]
        if hot > 0:
            # one range leaseholder takes the hot share, capped at one node's throughput
            return min(usable, s["writes_per_node"] / hot)
        return usable
    if stage == "kafka":
        consume = min(s["partitions"], s["consumers"]) * s["consumer_msgs"]
        return min(s["partitions"] * s["msgs_per_partition"], consume)
    return s["workers"] * s["wf_per_worker"]


def _redis_notes(s: dict, load: float) -> dict:
    mem = s["shards"] * s["mem_gb_per_shard"]
    evicting = mem < s["working_set_gb"] * 1.1
    return {"memory_gb": mem, "working_set_gb": s["working_set_gb"], "evicting": evicting}


def evaluate(cfg: dict, multiplier: float) -> dict:
    rps = BASELINE_RPS * multiplier
    stages = []
    for key in PLATFORM:
        arrival = rps * FANOUT[key]
        if key == "redis":
            arrival = rps
        cap = capacity(key, cfg)
        rho = arrival / cap
        base = cfg[key]["base_ms"]
        p99 = round(base * 3.2 / (1 - rho), 1) if rho < 0.97 else None
        row = {"stage": key, "label": cfg[key]["label"], "arrival": round(arrival), "capacity": round(cap),
               "utilisation": round(rho, 2), "p99_ms": p99,
               "status": "saturated" if rho >= 1 else "hot" if rho >= SATURATED else "ok"}
        if key == "kafka":
            lag_per_min = max(0.0, arrival - cap) * 60
            row["lag_growth_per_min"] = round(lag_per_min)
        if key == "crdb" and cfg[key]["hot_key_share"] > 0:
            row["note"] = f"{int(cfg[key]['hot_key_share'] * 100)}% of writes land on one range ({cfg[key]['key']})"
        if key == "redis":
            row.update(_redis_notes(cfg[key], arrival))
        stages.append(row)
    worst = max(stages, key=lambda r: r["utilisation"])
    return {"rps": round(rps), "multiplier": multiplier, "stages": stages, "bottleneck": worst["stage"],
            "ok": all(r["utilisation"] < SATURATED for r in stages)}


def plan(cfg: dict, multiplier: float) -> list[dict]:
    """Smallest per-stage changes that bring every stage under TARGET utilisation, each with the knob it turns."""
    rps = BASELINE_RPS * multiplier
    work = deepcopy(cfg)
    changes: list[dict] = []
    for key in PLATFORM:
        arrival = rps * FANOUT[key]
        s = work[key]
        before = capacity(key, work)
        if before and arrival / before < TARGET and not (key == "redis" and _redis_notes(s, arrival)["evicting"]):
            continue
        if key == "crdb" and s["hot_key_share"] > 0:
            s["hot_key_share"] = 0.0
            changes.append({"stage": key, "knob": "primary key", "from": "sequential ledger_id",
                            "to": "hash-sharded index on ledger_id", "why": "removes the single hot range"})
        if key == "kafka":
            need = math.ceil(arrival / TARGET / min(s["msgs_per_partition"], s["consumer_msgs"]))
            need = min(max(need, s["partitions"]), s["max_partitions"])
            if need != s["partitions"] or s["consumers"] < need:
                changes.append({"stage": key, "knob": "partitions and consumers",
                                "from": f"{s['partitions']} / {s['consumers']}", "to": f"{need} / {need}",
                                "why": "consumers cap throughput at min(partitions, consumers)"})
                s["partitions"] = s["consumers"] = need
        _grow(key, s, arrival, changes)
    return changes


def _grow(key: str, s: dict, arrival: float, changes: list[dict]) -> None:
    knob = {"eks": "nodes", "redis": "shards", "crdb": "nodes", "temporal": "workers"}.get(key)
    if not knob:
        return
    cfg = {key: s}
    start = s[knob]
    limit = s.get("max_" + knob, start)
    while arrival / capacity(key, cfg) >= TARGET and s[knob] < limit:
        s[knob] += 1
    if key == "redis":
        while s["shards"] * s["mem_gb_per_shard"] < s["working_set_gb"] * 1.1 and s["shards"] < limit:
            s["shards"] += 1
    if s[knob] != start:
        changes.append({"stage": key, "knob": knob, "from": start, "to": s[knob],
                        "why": "utilisation above 70% at this load" if key != "redis" else
                        "throughput and memory headroom (evictions turn hits into database reads)"})


def apply_plan(cfg: dict, multiplier: float) -> dict:
    out = deepcopy(cfg)
    for ch in plan(cfg, multiplier):
        s = out[ch["stage"]]
        if ch["knob"] == "primary key":
            s["hot_key_share"] = 0.0
        elif ch["knob"] == "partitions and consumers":
            s["partitions"] = s["consumers"] = int(ch["to"].split(" / ")[0])
        else:
            s[ch["knob"]] = ch["to"]
    return out
