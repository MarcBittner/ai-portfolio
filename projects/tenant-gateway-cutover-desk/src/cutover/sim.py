"""One simulated hour, a minute at a time: rate limit, budget, per-tenant cache, priority routing, autoscaling."""

import math

from .schema import Pool, Scenario, Tenant

MINUTES = 60
INPUT_WEIGHT = 0.15  # an input token costs a GPU far less than a generated one
TARGET_UTIL = 0.75
BASE_TTFT_MS = 250


def work(tenant: Tenant) -> float:
    return tenant.output_tokens + INPUT_WEIGHT * tenant.input_tokens


def allowed_route(scenario: Scenario, tenant: Tenant) -> list[str]:
    external = {p.name for p in scenario.pools if p.external}
    blocked = tenant.restricted and scenario.enforce_data_boundary
    return [r for r in tenant.route if not (blocked and r in external)]


def wanted(pool: Pool, demand: float) -> int:
    need = math.ceil(demand / (pool.tokens_per_s * 60 * TARGET_UTIL))
    return max(pool.min_replicas, min(pool.max_replicas, need))


def simulate(scenario: Scenario) -> dict:
    pools = {p.name: p for p in scenario.pools}
    drill = scenario.drill
    ready = {name: p.min_replicas for name, p in pools.items()}
    pending: dict[str, list[tuple[int, int]]] = {name: [] for name in pools}
    keys = ("offered", "served", "cached", "limited", "over_budget", "unserved", "failover", "external")
    totals = {t.name: {**dict.fromkeys(keys, 0.0), "tokens": 0.0, "wait": 0.0} for t in scenario.tenants}
    replica_minutes = dict.fromkeys(pools, 0)
    external_tokens = dict.fromkeys(pools, 0.0)
    peak = dict.fromkeys(pools, 0.0)
    timeline = []
    for minute in range(MINUTES):
        for name, queue in pending.items():
            ready[name] += sum(n for at, n in queue if at <= minute)
            pending[name] = [(at, n) for at, n in queue if at > minute]
        in_drill = drill.start_min <= minute < drill.end_min
        lost = {name: drill.replicas_lost if in_drill and name == drill.pool else 0 for name in pools}
        up = {name: max(0, ready[name] - lost[name]) for name in pools}
        capacity = {name: up[name] * p.tokens_per_s * 60 for name, p in pools.items()}
        free = dict(capacity)
        demand = dict.fromkeys(pools, 0.0)
        row = {"minute": minute, "served": 0.0, "unserved": 0.0, "limited": 0.0}
        shares = []
        for tenant in sorted(scenario.tenants, key=lambda t: t.priority):
            total = totals[tenant.name]
            surge = drill.surge_factor if in_drill and tenant.name == drill.surge_tenant else 1.0
            offered = tenant.requests_per_min * surge
            admitted = min(offered, tenant.rpm_limit)
            per_request = tenant.input_tokens + tenant.output_tokens
            left = max(0.0, tenant.hour_token_budget - total["tokens"]) / per_request
            over = max(0.0, admitted - left)
            admitted -= over
            cached = admitted * tenant.repeat_share if tenant.cache else 0.0
            need = (admitted - cached) * work(tenant)
            route = allowed_route(scenario, tenant)
            if route:
                demand[route[0]] += need
            placed = []
            for index, name in enumerate(route):
                take = min(need, free[name])
                if take <= 0:
                    continue
                if index:
                    demand[name] += take
                free[name] -= take
                need -= take
                requests = take / work(tenant)
                placed.append((name, requests))
                total["failover"] += requests if index else 0
                if pools[name].external:
                    total["external"] += requests
                    external_tokens[name] += requests * per_request
            unserved = need / work(tenant)
            served = cached + sum(r for _, r in placed)
            for key, value in (("offered", offered), ("served", served), ("cached", cached),
                               ("limited", offered - admitted - over), ("over_budget", over), ("unserved", unserved)):
                total[key] += value
            total["tokens"] += (served - cached) * per_request
            row["served"] += served
            row["unserved"] += unserved
            row["limited"] += offered - admitted
            shares.append((total, placed))
        util = {name: 1 - free[name] / capacity[name] if capacity[name] else 0.0 for name in pools}
        for total, placed in shares:
            for name, requests in placed:
                load = min(util[name], 0.97)
                total["wait"] += requests * BASE_TTFT_MS * (1 + load**4 / (1 - load))
        for name, pool in pools.items():
            peak[name] = max(peak[name], util[name])
            replica_minutes[name] += up[name]
            queued = sum(n for _, n in pending[name])
            target = wanted(pool, demand[name])
            extra = min(target - ready[name] - queued, pool.max_replicas - ready[name] - queued)
            if extra > 0:
                if pool.startup_min:
                    pending[name].append((minute + pool.startup_min, extra))
                else:
                    ready[name] += extra
            elif target < ready[name] and not queued and not in_drill and demand[name] < capacity[name] * 0.4:
                ready[name] -= 1
        row["replicas"] = sum(up.values())
        timeline.append({k: round(v, 1) for k, v in row.items()})
    return {"totals": totals, "timeline": timeline, "peak": peak,
            "replica_minutes": replica_minutes, "external_tokens": external_tokens}
