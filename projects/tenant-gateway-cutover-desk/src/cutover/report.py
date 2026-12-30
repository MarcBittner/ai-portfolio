"""Turns a simulated hour into per-tenant figures, go/no-go checks and a tested fix."""

from .schema import Scenario
from .sim import simulate

SLO_SERVED = 99.0


def pct(part: float, whole: float) -> float:
    return round(100 * part / whole, 1) if whole else 0.0


def tenant_rows(scenario: Scenario, run: dict) -> list[dict]:
    rows = []
    for t in scenario.tenants:
        x = run["totals"][t.name]
        routed = x["served"] - x["cached"]
        rows.append({
            "name": t.name, "restricted": t.restricted, "requests": round(x["offered"]),
            "served_pct": pct(x["served"], x["offered"]), "rate_limited": round(x["limited"]),
            "over_budget": round(x["over_budget"]), "no_capacity": round(x["unserved"]),
            "cache_pct": pct(x["cached"], x["served"]), "failover_pct": pct(x["failover"], routed),
            "external_requests": round(x["external"]), "tokens_m": round(x["tokens"] / 1e6, 2),
            "ttft_ms": round(x["wait"] / routed) if routed else 0,
        })
    return rows


def checks(scenario: Scenario, rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        ok = r["served_pct"] >= SLO_SERVED or r["requests"] == 0
        why = [f"{r[k]:,} {label}" for k, label in
               (("no_capacity", "found no free GPU"), ("rate_limited", "hit the rate limit"),
                ("over_budget", "were over the token budget")) if r[k]]
        out.append({"ok": ok, "title": f"{r['name']}: {r['served_pct']}% served (target {SLO_SERVED:.0f}%)",
                    "detail": "; ".join(why) or "nothing turned away"})
    leaks = [r for r in rows if r["restricted"] and r["external_requests"]]
    external = {p.name for p in scenario.pools if p.external}
    listed = [t.name for t in scenario.tenants if t.restricted and external & set(t.route)]
    detail = "; ".join(f"{r['name']} sent {r['external_requests']:,} requests to an outside pool" for r in leaks)
    if not detail and listed:
        detail = f"the gateway drops the outside pool from the route of {', '.join(listed)}"
    out.append({"ok": not leaks, "title": "Restricted data stays on the customer's own GPUs",
                "detail": detail or "no restricted tenant lists an outside pool"})
    return out


def cost(scenario: Scenario, run: dict) -> dict:
    gpu = sum(run["replica_minutes"][p.name] / 60 * p.usd_per_replica_hour for p in scenario.pools)
    out = sum(run["external_tokens"][p.name] / 1e6 * p.usd_per_m_tokens for p in scenario.pools)
    return {"own_gpus_usd": round(gpu, 2), "outside_usd": round(out, 2), "total_usd": round(gpu + out, 2)}


def lost(run: dict) -> float:
    return sum(x["unserved"] + x["limited"] for x in run["totals"].values())


def candidates(scenario: Scenario):
    for i, pool in enumerate(scenario.pools):
        if pool.external or pool.max_replicas >= 64:
            continue
        more = pool.model_copy(update={"max_replicas": pool.max_replicas + 1})
        warm = pool.model_copy(update={"min_replicas": pool.min_replicas + 1,
                                       "max_replicas": max(pool.max_replicas, pool.min_replicas + 1)})
        for new, text in ((more, f"{pool.name}: allow {more.max_replicas} replicas (maximum)"),
                          (warm, f"{pool.name}: keep {warm.min_replicas} replicas warm (minimum)")):
            pools = [*scenario.pools[:i], new, *scenario.pools[i + 1:]]
            yield f"{pool.name}:{'max' if new is more else 'min'}", text, scenario.model_copy(update={"pools": pools})
    for i, t in enumerate(scenario.tenants):
        surge = scenario.drill.surge_factor if t.name == scenario.drill.surge_tenant else 1
        peak = int(t.requests_per_min * surge) + 1
        if t.rpm_limit < peak:
            new = t.model_copy(update={"rpm_limit": peak})
            tenants = [*scenario.tenants[:i], new, *scenario.tenants[i + 1:]]
            yield (f"{t.name}:rpm", f"{t.name}: raise the rate limit to {peak} a minute",
                   scenario.model_copy(update={"tenants": tenants}))


def passing(scenario: Scenario, run: dict) -> bool:
    return all(c["ok"] for c in checks(scenario, tenant_rows(scenario, run)))


def suggest(scenario: Scenario) -> dict:
    """Greedy: keep the single change that rescues the most requests, re-running the hour each time."""
    steps: dict[str, str] = {}
    current, run = scenario, simulate(scenario)
    if not current.enforce_data_boundary and any(t.restricted for t in current.tenants):
        current = current.model_copy(update={"enforce_data_boundary": True})
        steps["boundary"] = "turn the data boundary on"
        run = simulate(current)
    for _ in range(24):
        if passing(current, run):
            break
        options = [(lost(r := simulate(s)), sum(p.min_replicas for p in s.pools), key, text, s, r)
                   for key, text, s in candidates(current)]
        if not options:
            break
        best = min(options, key=lambda o: o[:2])
        if best[0] >= lost(run) - 0.5:
            break
        _, _, key, text, current, run = best
        steps[key] = text
    return {"changes": list(steps.values()), "passes": passing(current, run), "scenario": current.model_dump()}


def report(scenario: Scenario) -> dict:
    run = simulate(scenario)
    rows = tenant_rows(scenario, run)
    results = checks(scenario, rows)
    return {"go": all(c["ok"] for c in results), "checks": results, "tenants": rows, "timeline": run["timeline"],
            "pools": [{"name": p.name, "peak_pct": round(100 * run["peak"][p.name])} for p in scenario.pools],
            "cost": cost(scenario, run)}
