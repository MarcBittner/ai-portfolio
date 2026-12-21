"""Deterministic model: platform metrics, CI critical path, burst-traffic latency and changes."""

from __future__ import annotations

import math
from typing import Any

from . import data

Env = dict[str, Any]


def vkey(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.lstrip("v").split("."))


def azs_used(env: Env) -> int:
    return sum(1 for n in env["cockroach"]["azs"].values() if n > 0)


def latest_module(env: Env, name: str) -> dict[str, Any]:
    return next(m for m in env["goldenpath"]["modules"] if m["name"] == name)


def service_stale(env: Env, svc: dict[str, Any]) -> bool:
    mod = latest_module(env, svc["module"])
    owned = env["goldenpath"]["ownership"].get(svc["team"], False)
    return svc["version"] != mod["latest"] or not owned


def stale_services(env: Env) -> list[dict[str, Any]]:
    return [s for s in env["goldenpath"]["services"] if service_stale(env, s)]


def open_tickets(env: Env) -> int:
    return sum(s["tickets"] for s in stale_services(env))


# --- CI pipeline ---------------------------------------------------------

def ci_tasks(env: Env) -> list[dict[str, Any]]:
    ci = env["cicd"]
    build = 120 if ci["cache"] else 240
    total_unit = 1200 if ci["cache"] else 1440
    unit_each = math.ceil(total_unit / ci["unit_shards"])
    tasks: list[dict[str, Any]] = [
        {"id": "checkout", "deps": [], "sec": 30},
        {"id": "build", "deps": ["checkout"], "sec": build},
    ]
    units = [f"unit-{i}" for i in range(1, ci["unit_shards"] + 1)]
    for u in units:
        tasks.append({"id": u, "deps": ["build"], "sec": unit_each})
    scan_sec = 120 if ci["cache"] else 180
    tasks.append({"id": "scan", "deps": ["build"] if ci["scan_parallel"] else units, "sec": scan_sec})
    if ci["smoke_e2e"]:
        e2e = [f"e2e-{i}" for i in range(1, 3)]
        e2e_sec = 150
    else:
        e2e = [f"e2e-{i}" for i in range(1, 6)]
        e2e_sec = 320
    for e in e2e:
        tasks.append({"id": e, "deps": ["build"], "sec": e2e_sec})
    tasks.append({"id": "deploy", "deps": ["scan", *e2e], "sec": 90})
    return tasks


def schedule(tasks: list[dict[str, Any]], runners: int) -> tuple[int, dict[str, int]]:
    """Greedy list scheduler on a fixed runner pool. Returns (makespan seconds, id -> end second)."""
    order = {t["id"]: i for i, t in enumerate(tasks)}
    by_id = {t["id"]: t for t in tasks}
    pending = list(by_id)
    done: dict[str, int] = {}
    running: list[tuple[int, str]] = []
    now = 0
    while pending or running:
        free = runners - len(running)
        ready = [by_id[i] for i in pending if all(d in done and done[d] <= now for d in by_id[i]["deps"])]
        ready.sort(key=lambda t: (-t["sec"], order[t["id"]]))
        while free > 0 and ready:
            t = ready.pop(0)
            pending.remove(t["id"])
            running.append((now + t["sec"], t["id"]))
            free -= 1
        if not running:
            break
        now = min(end for end, _ in running)
        still = []
        for end, id_ in running:
            if end <= now:
                done[id_] = end
            else:
                still.append((end, id_))
        running = still
    return (max(done.values()) if done else 0), done


def ci_minutes(env: Env) -> float:
    makespan, _ = schedule(ci_tasks(env), env["cicd"]["runner_pool"])
    return round(makespan / 60.0, 1)


# --- Burst traffic -------------------------------------------------------

def burst(env: Env, multiplier: float | None = None) -> dict[str, Any]:
    pol = env["policy"]
    mult = pol["burst_multiplier"] if multiplier is None else float(multiplier)
    mult = max(1.0, min(mult, 8.0))
    rps = round(pol["peak_rps"] * mult, 1)

    eks, crdb, kafka, temporal, redis = (
        env["eks"], env["cockroach"], env["kafka"], env["temporal"], env["redis"])

    api_nodes = next(g for g in eks["nodegroups"] if g["id"] == "ng-api")
    pod_slots = min(eks["hpa_max"], api_nodes["max_nodes"] * 2)
    eks_cap = pod_slots * 25.0
    eks_util = rps / eks_cap if eks_cap else 99.0
    if eks_util <= 0.9:
        eks_p99 = 6.0 + eks_util * 4.0
    else:
        eks_p99 = 6.0 + 4.0 * 0.9 + (eks_util - 0.9) * 800.0
    dropped = round(min(8.0, max(0.0, eks_util - 0.95) * 20.0), 2)
    eks_ok = eks_util <= 0.9

    redis_ops = rps * 4.0
    redis_cap = redis["shards"] * 6000.0
    redis_util = redis_ops / redis_cap if redis_cap else 99.0
    redis_p99 = 1.5 + max(0.0, redis_util - 0.55) * 400.0
    redis_ok = redis_util <= 0.9 and redis["conn_pct"] <= pol["max_redis_conn_pct"]

    txn = rps * 0.15
    crdb_cap = crdb["nodes"] * 60.0
    crdb_util = txn / crdb_cap if crdb_cap else 99.0
    crdb_p99 = 10.0 + crdb["lease_skew_pct"] * 0.35 + max(0.0, crdb_util - 0.6) * 300.0
    crdb_ok = crdb_util <= 0.9 and azs_used(env) >= pol["min_azs"]

    max_lag = max(kafka["lag_per_partition"]) if kafka["lag_per_partition"] else 0
    kafka_ok = max_lag <= pol["max_kafka_lag"] and kafka["min_insync_replicas"] >= 2
    temporal_ok = temporal["workers"] >= pol["min_temporal_workers"] and temporal["backlog"] <= pol["max_temporal_backlog"]

    edge_ms = 4.0
    p99 = round(edge_ms + eks_p99 + redis_p99 + crdb_p99, 1)
    slo = pol["p99_slo_ms"]
    stages = [
        {"name": "Edge (ALB + WAF)", "kind": "latency", "value": edge_ms, "unit": "ms", "ok": True,
         "detail": f"{edge_ms:g} ms p99 at the load balancer and web firewall"},
        {"name": "EKS card-auth-api", "kind": "latency", "value": round(eks_p99, 1), "unit": "ms",
         "ok": eks_ok, "util": round(eks_util, 2), "capacity_rps": round(eks_cap, 0),
         "detail": f"{pod_slots} pod slots x 25 rps = {eks_cap:,.0f} rps capacity at {rps:,.0f} rps "
                   f"({eks_util:.2f}x)"},
        {"name": "ElastiCache Redis", "kind": "latency", "value": round(redis_p99, 1), "unit": "ms",
         "ok": redis_ok, "util": round(redis_util, 2), "shards": redis["shards"],
         "detail": f"{redis['shards']} shard(s) x 6,000 ops/s at {redis_ops:,.0f} ops/s "
                   f"({redis_util:.2f}x); connections {redis['conn_pct']}% of {redis['max_clients']:,}"},
        {"name": "CockroachDB", "kind": "latency", "value": round(crdb_p99, 1), "unit": "ms",
         "ok": crdb_ok, "util": round(crdb_util, 2), "azs": azs_used(env),
         "detail": f"{crdb['nodes']} nodes, {azs_used(env)} AZ(s), lease skew {crdb['lease_skew_pct']}% at "
                   f"{txn:,.0f} txn/s ({crdb_util:.2f}x)"},
        {"name": "Kafka card-auth-events", "kind": "lag", "value": max_lag, "unit": "msgs",
         "ok": kafka_ok, "partitions": kafka["partitions"], "isr": kafka["min_insync_replicas"],
         "detail": f"{kafka['partitions']} partitions, max lag {max_lag:,} (limit {pol['max_kafka_lag']:,}), "
                   f"min.insync.replicas {kafka['min_insync_replicas']}"},
        {"name": "Temporal card-settlement", "kind": "backlog", "value": temporal["backlog"],
         "unit": "workflows", "ok": temporal_ok, "workers": temporal["workers"],
         "detail": f"{temporal['workers']} workers, backlog {temporal['backlog']:,} "
                   f"({temporal['backlog_rate_per_min']:+d}/min)"},
    ]
    ok = p99 <= slo and dropped == 0 and all(s["ok"] for s in stages)
    return {"rps": rps, "multiplier": mult, "p99_ms": p99, "slo_ms": slo, "dropped_pct": dropped,
            "stages": stages, "ok": ok, "verdict": "PASS" if ok else "FAIL"}


# --- Metrics -------------------------------------------------------------

def metrics(env: Env) -> dict[str, Any]:
    eks, crdb, kafka, temporal, redis, ci = (
        env["eks"], env["cockroach"], env["kafka"], env["temporal"], env["redis"], env["cicd"])
    b = burst(env)
    return {
        "eks_version": eks["version"],
        "support_days": eks["support_days"],
        "eks_hpa_max": eks["hpa_max"],
        "eks_api_max_nodes": next(g["max_nodes"] for g in eks["nodegroups"] if g["id"] == "ng-api"),
        "crdb_nodes": crdb["nodes"],
        "crdb_azs": azs_used(env),
        "crdb_skew_pct": crdb["lease_skew_pct"],
        "kafka_partitions": kafka["partitions"],
        "kafka_max_lag": max(kafka["lag_per_partition"]) if kafka["lag_per_partition"] else 0,
        "kafka_isr": kafka["min_insync_replicas"],
        "temporal_workers": temporal["workers"],
        "temporal_backlog": temporal["backlog"],
        "redis_shards": redis["shards"],
        "redis_conn_pct": redis["conn_pct"],
        "ci_minutes": ci_minutes(env),
        "static_keys": len(ci["static_keys"]),
        "unsigned": ci["artifacts_30d"] - ci["signed_30d"],
        "open_tickets": open_tickets(env),
        "stale_services": len(stale_services(env)),
        "burst_p99_ms": b["p99_ms"],
        "burst_dropped_pct": b["dropped_pct"],
    }


def summary(env: Env) -> dict[str, Any]:
    svcs = []
    for s in env["goldenpath"]["services"]:
        mod = latest_module(env, s["module"])
        svcs.append({**s, "latest": mod["latest"], "module_engine": mod["engine"],
                     "owned": env["goldenpath"]["ownership"].get(s["team"], False),
                     "stale": service_stale(env, s)})
    return {
        "name": env["name"],
        "metrics": metrics(env),
        "services": svcs,
        "ci": {"minutes": ci_minutes(env), "runner_pool": env["cicd"]["runner_pool"],
               "target_min": env["policy"]["ci_target_min"]},
        "burst": burst(env),
    }


# --- Changes -------------------------------------------------------------

KINDS = ("eks_scale", "upgrade", "addon", "crdb_zone", "kafka_scale", "temporal_workers",
         "redis_shards", "ci_speed", "ci_supply_chain", "iac_handover")


def parse(change: str) -> tuple[str, list[str]]:
    kind, *a = change.split(":")
    if kind not in KINDS:
        raise ValueError(change)
    return kind, a


def _spread(total: int, n: int) -> list[int]:
    if n <= 0:
        return []
    q, r = divmod(total, n)
    return [q + (1 if i < r else 0) for i in range(n)]


def apply_change(env: Env, change: str) -> Env:
    env = data.clone(env)
    kind, a = parse(change)
    pol = env["policy"]
    if kind == "eks_scale":
        api = next(g for g in env["eks"]["nodegroups"] if g["id"] == "ng-api")
        api["max_nodes"] = max(api["max_nodes"], pol["min_eks_node_max"])
        env["eks"]["hpa_max"] = max(env["eks"]["hpa_max"], pol["min_eks_hpa_max"])
    elif kind == "upgrade":
        env["eks"]["version"] = a[0]
        env["eks"]["support_days"] = data.SUPPORT_DAYS[a[0]]
    elif kind == "addon":
        if a[0] not in env["eks"]["addons"]:
            raise KeyError(a[0])
        env["eks"]["addons"][a[0]] = a[1]
    elif kind == "crdb_zone":
        c = env["cockroach"]
        c["nodes"] = max(c["nodes"], 6)
        c["azs"] = {k: 2 for k in ("us-east-1a", "us-east-1b", "us-east-1c")}
        c["lease_skew_pct"] = min(c["lease_skew_pct"], 24)
    elif kind == "kafka_scale":
        k = env["kafka"]
        total = sum(k["lag_per_partition"])
        k["partitions"] = max(k["partitions"], pol["min_kafka_partitions"])
        k["min_insync_replicas"] = max(k["min_insync_replicas"], 2)
        k["lag_per_partition"] = _spread(total, k["partitions"])
    elif kind == "temporal_workers":
        t = env["temporal"]
        t["workers"] = max(t["workers"], pol["min_temporal_workers"])
        t["backlog"] = 0
        t["backlog_rate_per_min"] = 0
        t["rate_limit_per_sec"] = 2000
    elif kind == "redis_shards":
        r = env["redis"]
        r["shards"] = max(r["shards"], pol["min_redis_shards"])
        r["cluster_mode"] = True
        r["conn_pct"] = round(r["conn_pct"] / r["shards"], 1)
    elif kind == "ci_speed":
        ci = env["cicd"]
        ci["cache"] = True
        ci["unit_shards"] = max(ci["unit_shards"], 8)
        ci["scan_parallel"] = True
        ci["smoke_e2e"] = True
    elif kind == "ci_supply_chain":
        ci = env["cicd"]
        ci["static_keys"] = []
        ci["oidc"] = True
        ci["signed_30d"] = ci["artifacts_30d"]
    elif kind == "iac_handover":
        name = a[0]
        svc = next((s for s in env["goldenpath"]["services"] if s["service"] == name), None)
        if svc is None:
            raise KeyError(name)
        mod = latest_module(env, svc["module"])
        svc["version"] = mod["latest"]
        svc["engine"] = mod["engine"]
        svc["tickets"] = 0
        env["goldenpath"]["ownership"][svc["team"]] = True
    return env
