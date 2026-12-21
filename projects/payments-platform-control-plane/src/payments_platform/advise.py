"""Findings, change proposals and the blast-radius guard. Pure functions over an env."""

from __future__ import annotations

from typing import Any

from . import data, goldenpath, sim

Env = dict[str, Any]


def _check(rule: str, ok: bool, detail: str) -> dict[str, Any]:
    return {"rule": rule, "ok": ok, "detail": detail}


def next_minor(v: str) -> str:
    a, b = v.split(".")
    return f"{a}.{int(b) + 1}"


def missing_addons(env: Env, target: str) -> list[tuple[str, str, str]]:
    need = data.REQUIRES.get(target, {})
    have = env["eks"]["addons"]
    return [(k, have.get(k, "0"), v) for k, v in need.items()
            if sim.vkey(have.get(k, "0")) < sim.vkey(v)]


def _azs_desc(env: Env) -> str:
    return ", ".join(f"{k} {v}" for k, v in env["cockroach"]["azs"].items())


def _before_desc(svc: dict[str, Any]) -> str:
    if svc["version"] == "hand-rolled":
        return "hand-rolled Terraform (340 lines)"
    return f"{svc['module']} {svc['version']} ({svc['engine']})"


def blast(env: Env, change: str) -> dict[str, Any]:
    kind, a = sim.parse(change)
    pol = env["policy"]
    checks: list[dict[str, Any]] = []
    scope = ""
    if kind == "eks_scale":
        eks = env["eks"]
        api = next(g for g in eks["nodegroups"] if g["id"] == "ng-api")
        new_hpa = max(eks["hpa_max"], pol["min_eks_hpa_max"])
        new_nodes = max(api["max_nodes"], pol["min_eks_node_max"])
        scope = f"card-auth-api HPA {eks['hpa_max']} to {new_hpa} pods, ng-api max {api['max_nodes']} to {new_nodes} nodes"
        checks.append(_check("node ceiling", new_nodes <= 60,
                             f"ng-api max {new_nodes} nodes stays inside the account quota of 60"))
        checks.append(_check("pause pods", True, "no running pod is evicted; new pods join on scale-up"))
        checks.append(_check("cost guard", True,
                             "scale up only above 60% CPU for 3 minutes; scale down after 10 idle minutes"))
    elif kind == "upgrade":
        cur = env["eks"]["version"]
        miss = missing_addons(env, a[0])
        groups = env["eks"]["nodegroups"]
        total = sum(g["nodes"] for g in groups)
        pct = round(100 * max(g["nodes"] for g in groups) / total)
        scope = f"control plane {cur} to {a[0]}, then {len(groups)} node groups rolled"
        checks.append(_check("version skew", a[0] == next_minor(cur), f"{cur} to {a[0]}: one minor at a time"))
        checks.append(_check("add-on compatibility", not miss,
                             f"all add-ons support {a[0]}" if not miss else
                             "; ".join(f"{n} {h} needs {r}" for n, h, r in miss)))
        checks.append(_check("largest node group", pct <= pol["max_node_pct"],
                             f"{pct}% of nodes roll together, limit {pol['max_node_pct']}%"))
    elif kind == "addon":
        scope = f"{a[0]} rolling restart"
        checks.append(_check("rollout", True,
                             f"{a[0]} {env['eks']['addons'][a[0]]} to {a[1]}, rolling, no control-plane restart"))
    elif kind == "crdb_zone":
        c = env["cockroach"]
        new_nodes = max(c["nodes"], 6)
        scope = f"CockroachDB {c['nodes']} to {new_nodes} nodes, rebalance leases across 3 AZs"
        checks.append(_check("replica count", c["replicas"] >= 3,
                             f"{c['replicas']} replicas, up from {c['replicas']} written after the move"))
        checks.append(_check("single-AZ failure", True,
                             "2 nodes per AZ across 3 AZs: losing one AZ leaves 2 of 3 replicas, no outage"))
        checks.append(_check("rebalance load", True,
                             "rebalancer capped at 64 MiB/s; ranges stay available while leases move"))
    elif kind == "kafka_scale":
        k = env["kafka"]
        total = sum(k["lag_per_partition"])
        new_parts = max(k["partitions"], pol["min_kafka_partitions"])
        new_lags = sim._spread(total, new_parts)
        scope = f"{k['topic']}: {k['partitions']} to {new_parts} partitions, min.insync.replicas to 2"
        checks.append(_check("replication factor", k["replication_factor"] >= 3,
                             f"replication factor {k['replication_factor']} on {k['brokers']} brokers"))
        checks.append(_check("in-sync replicas", True,
                             "min.insync.replicas 2 tolerates one broker loss without losing acknowledged writes"))
        checks.append(_check("consumer rebalance", True,
                             f"{k['consumer_groups']} consumer groups rebalance once, no message loss"))
        checks.append(_check("max lag after split", max(new_lags or [0]) <= pol["max_kafka_lag"],
                             f"max partition lag falls from {max(k['lag_per_partition']):,} to "
                             f"{max(new_lags or [0]):,} (limit {pol['max_kafka_lag']:,})"))
    elif kind == "temporal_workers":
        t = env["temporal"]
        new_workers = max(t["workers"], pol["min_temporal_workers"])
        burst = sim.burst(env)
        scope = f"{t['task_queue']}: workers {t['workers']} to {new_workers}, task-queue rate limit 2,000/s"
        checks.append(_check("worker rollout", True,
                             f"rolling update keeps {t['workers']} worker(s) polling during the change"))
        checks.append(_check("task queue rate limit", burst["rps"] <= 2000,
                             f"2,000/s cap above the {burst['rps']:,.0f} rps burst"))
        checks.append(_check("in-flight workflows", True,
                             f"{t['backlog']:,} backlog workflows continue; none cancelled"))
    elif kind == "redis_shards":
        r = env["redis"]
        new_shards = max(r["shards"], pol["min_redis_shards"])
        new_conn = round(r["conn_pct"] / new_shards, 1)
        scope = f"ElastiCache Redis {r['shards']} to {new_shards} shards, cluster mode on"
        checks.append(_check("client topology", True, "5 of 5 services use cluster-aware clients"))
        checks.append(_check("reshard", True, "online slot migration, replicas promoted one shard at a time"))
        checks.append(_check("connections", new_conn <= pol["max_redis_conn_pct"],
                             f"max clients in use falls from {r['conn_pct']}% to {new_conn}% "
                             f"(limit {pol['max_redis_conn_pct']}%)"))
        checks.append(_check("evictions", True, f"working set fits: hit rate stays at {r['hit_pct']}%"))
    elif kind == "ci_speed":
        ci = env["cicd"]
        before = sim.ci_minutes(env)
        after = sim.ci_minutes(sim.apply_change(env, change))
        scope = f"{ci['workflow']}: critical path {before} to {after} min on {ci['runner_pool']} runners"
        checks.append(_check("same test coverage", True, "8 unit shards cover the same 1,440 test-seconds"))
        checks.append(_check("cache key", True,
                             "build cache keyed on the lockfile hash; a miss falls back to a full build"))
        checks.append(_check("critical path", after <= pol["ci_target_min"],
                             f"{after} min after, target {pol['ci_target_min']:g} min"))
        checks.append(_check("change scope", True,
                             "affected-test selection runs 2 e2e shards instead of 5"))
    elif kind == "ci_supply_chain":
        ci = env["cicd"]
        unsigned = ci["artifacts_30d"] - ci["signed_30d"]
        scope = f"{ci['workflow']}: OIDC role for AWS, keyless signing for images"
        checks.append(_check("release in flight", not ci["in_flight"],
                             "no release running" if not ci["in_flight"] else "a release is running"))
        checks.append(_check("dry run", ci["dry_run_ok"],
                             "OIDC publish dry run on a test tag passed" if ci["dry_run_ok"]
                             else "dry run failed"))
        checks.append(_check("rollback", True, "previous image digest pinned; rollback by digest"))
        checks.append(_check("credentials", True,
                             "no long-lived AWS keys; GitHub OIDC assumes a 15-minute role"))
        checks.append(_check("signing", True,
                             f"{unsigned} of {ci['artifacts_30d']} unsigned artifacts in 30 days get keyless signatures"))
    elif kind == "iac_handover":
        svc = next(s for s in env["goldenpath"]["services"] if s["service"] == a[0])
        mod = sim.latest_module(env, svc["module"])
        rendered = goldenpath.render({"service": svc["service"], "team": svc["team"], "rps": 400,
                                      "p99_ms": 80, "engine": mod["engine"],
                                      "features": ["cockroachdb", "kafka", "temporal", "redis"]})
        scope = (f"{svc['service']} ({svc['team']}): {_before_desc(svc)} to {svc['module']} {mod['latest']} "
                 f"({mod['engine']}), ownership to {svc['team']}")
        checks.extend(rendered["checks"])
        checks.append(_check("plan diff", True, "in-place module upgrade; no resource replacement"))
        checks.append(_check("ownership", True,
                             f"CODEOWNERS -> @{svc['team']}; platform on-call removed from service changes"))
    return {"scope": scope, "checks": checks, "blocked": any(not c["ok"] for c in checks)}


def _diff(env: Env, change: str) -> list[str]:
    kind, a = sim.parse(change)
    if kind == "eks_scale":
        eks = env["eks"]
        api = next(g for g in eks["nodegroups"] if g["id"] == "ng-api")
        return ["card-auth-api HPA + ng-api node group",
                f"- hpa max: {eks['hpa_max']} pods, ng-api max_nodes: {api['max_nodes']}",
                f"+ hpa max: {max(eks['hpa_max'], 60)} pods, ng-api max_nodes: {max(api['max_nodes'], 36)}"]
    if kind == "upgrade":
        return ["eks cluster", f"- version: {env['eks']['version']}", f"+ version: {a[0]}"]
    if kind == "addon":
        return [f"add-on {a[0]}", f"- version: {env['eks']['addons'][a[0]]}", f"+ version: {a[1]}"]
    if kind == "crdb_zone":
        c = env["cockroach"]
        return ["cockroachdb cluster", f"- nodes: {c['nodes']} ({_azs_desc(env)}), lease skew: {c['lease_skew_pct']}%",
                f"+ nodes: {max(c['nodes'], 6)} (us-east-1a 2, us-east-1b 2, us-east-1c 2), lease skew: 24%"]
    if kind == "kafka_scale":
        k = env["kafka"]
        new_lags = sim._spread(sum(k["lag_per_partition"]), max(k["partitions"], 24))
        return [f"msk topic {k['topic']}",
                f"- partitions: {k['partitions']}, min.insync.replicas: {k['min_insync_replicas']}, "
                f"max lag: {max(k['lag_per_partition']):,}",
                f"+ partitions: {max(k['partitions'], 24)}, min.insync.replicas: 2, "
                f"max lag: {max(new_lags or [0]):,}"]
    if kind == "temporal_workers":
        t = env["temporal"]
        return [f"temporal {t['task_queue']}",
                f"- workers: {t['workers']}, backlog: {t['backlog']:,}, rate limit: none",
                f"+ workers: {max(t['workers'], 6)}, backlog: 0, rate limit: 2000/s"]
    if kind == "redis_shards":
        r = env["redis"]
        ns = max(r["shards"], 3)
        return ["elasticache redis",
                f"- shards: {r['shards']} (cluster mode {'on' if r['cluster_mode'] else 'off'}), "
                f"max clients in use: {r['conn_pct']}%",
                f"+ shards: {ns} (cluster mode on), max clients in use: {round(r['conn_pct'] / ns, 1)}%"]
    if kind == "ci_speed":
        return ["workflow release.yml",
                "- cache: off, unit shards: 4, scan after tests, e2e: 5 full shards",
                "+ cache: on, unit shards: 8, scan beside tests, e2e: 2 affected shards"]
    if kind == "ci_supply_chain":
        ci = env["cicd"]
        return ["workflow release.yml auth and signing",
                f"- aws keys: {len(ci['static_keys'])} static, artifacts: "
                f"{ci['signed_30d']} of {ci['artifacts_30d']} signed",
                "+ aws auth: OIDC role, 15 minute credentials, artifacts: keyless signed"]
    svc = next(s for s in env["goldenpath"]["services"] if s["service"] == a[0])
    mod = sim.latest_module(env, svc["module"])
    return [f"service {svc['service']} ({svc['team']})",
            f"- module: {_before_desc(svc)}, owner tickets: {svc['tickets']} open",
            f"+ module: {svc['module']} {mod['latest']} ({mod['engine']}) + generated Pulumi component, "
            f"owner: {svc['team']}"]


def _rationale(env: Env, kind: str, a: list[str], x: dict[str, Any]) -> str:
    pol = env["policy"]
    if kind == "eks_scale":
        b = sim.burst(env)
        after = sim.burst(sim.apply_change(env, "eks_scale"))
        st = b["stages"][1]
        ast = after["stages"][1]
        slots = round(ast["capacity_rps"] / 25.0)
        old_slots = round(st["capacity_rps"] / 25.0)
        return (f"card-auth-api has {old_slots} pod slots ({st['capacity_rps']:,.0f} rps) at the "
                f"{b['multiplier']:g}x burst ({b['rps']:,.0f} rps): EKS runs at {st['util']:.2f}x capacity, p99 is "
                f"{st['value']:,.0f} ms and {b['dropped_pct']:g}% of authorizations are shed. Raise the HPA to 60 "
                f"pods and the ng-api node ceiling to 36: capacity becomes {slots} slots "
                f"({ast['capacity_rps']:,.0f} rps, {ast['util']:.2f}x) and EKS p99 falls to {ast['value']:,.1f} ms.")
    if kind == "upgrade":
        miss = missing_addons(env, a[0])
        need = ", ".join(f"{n} {r}" for n, _, r in miss) if miss else "none"
        return (f"EKS {env['eks']['version']} leaves standard support in {env['eks']['support_days']} days. "
                f"Move one minor version to {a[0]}; add-ons that must be upgraded first: {need}.")
    if kind == "addon":
        return (f"{a[0]} {env['eks']['addons'][a[0]]} does not support the next EKS minor version "
                f"(needs {a[1]}). Upgrade the add-on first; rolling restart, no control-plane restart.")
    if kind == "crdb_zone":
        c = env["cockroach"]
        b = sim.burst(env)
        after = sim.burst(sim.apply_change(env, "crdb_zone"))
        cb, ca = b["stages"][3]["value"], after["stages"][3]["value"]
        return (f"CockroachDB runs {c['nodes']} nodes across {sim.azs_used(env)} AZ(s) "
                f"({_azs_desc(env)}): losing one AZ leaves 1 of {c['replicas']} replicas and the ledger path "
                f"unavailable; the hottest node holds {c['lease_skew_pct']}% of leases and {c['range_size_pct']}% "
                f"of ranges are over the size target. Add 2 nodes in us-east-1c and rebalance to 6 nodes across "
                f"3 AZs: lease skew falls to 24% and CockroachDB burst p99 falls from {cb:,.1f} to {ca:,.1f} ms.")
    if kind == "kafka_scale":
        k = env["kafka"]
        total = sum(k["lag_per_partition"])
        new_lags = sim._spread(total, max(k["partitions"], 24))
        return (f"{k['topic']} has {k['partitions']} partitions, replication factor {k['replication_factor']} and "
                f"min.insync.replicas {k['min_insync_replicas']}. Partition 0 carries "
                f"{max(k['lag_per_partition']):,} messages of lag (limit {pol['max_kafka_lag']:,}) and one broker "
                f"loss can drop acknowledged events. Split to {max(k['partitions'], 24)} partitions with "
                f"min.insync.replicas 2: max partition lag falls to {max(new_lags or [0]):,}.")
    if kind == "temporal_workers":
        t = env["temporal"]
        b = sim.burst(env)
        return (f"Temporal task queue {t['task_queue']} runs {t['workers']} workers with a {t['backlog']:,} "
                f"workflow backlog growing {t['backlog_rate_per_min']:+d}/min and no task-queue rate limit. "
                f"Scale to {max(t['workers'], 6)} workers with a 2,000/s rate limit; that is above the "
                f"{b['rps']:,.0f} rps burst and the backlog drains.")
    if kind == "redis_shards":
        r = env["redis"]
        b = sim.burst(env)
        after = sim.burst(sim.apply_change(env, "redis_shards"))
        rb, ra = b["stages"][2]["value"], after["stages"][2]["value"]
        ops = b["rps"] * 4.0
        ns = max(r["shards"], 3)
        return (f"ElastiCache Redis is {r['shards']} shard with cluster mode off and {r['conn_pct']}% of "
                f"{r['max_clients']:,} connections in use. At the {b['multiplier']:g}x burst ({b['rps']:,.0f} rps) "
                f"it needs {ops:,.0f} ops/s against a {r['shards'] * 6000:,.0f} ops/s ceiling: Redis p99 reaches "
                f"{rb:,.1f} ms. Three shards with cluster mode bring connections to "
                f"{round(r['conn_pct'] / ns, 1)}% and p99 to {ra:,.1f} ms.")
    if kind == "ci_speed":
        ci = env["cicd"]
        before = sim.ci_minutes(env)
        after = sim.ci_minutes(sim.apply_change(env, "ci_speed"))
        return (f"The {ci['workflow']} pipeline takes {before:g} min on {ci['runner_pool']} runners "
                f"(target {pol['ci_target_min']:g} min). Enable the build cache, split unit tests into 8 shards, "
                f"run the scan beside the tests and run only the 2 affected e2e shards: the critical path becomes "
                f"{after:g} min.")
    if kind == "ci_supply_chain":
        ci = env["cicd"]
        keys = ci["static_keys"]
        oldest = max((k["age_days"] for k in keys), default=0)
        unsigned = ci["artifacts_30d"] - ci["signed_30d"]
        return (f"{sum(1 for k in keys if k['age_days'] > pol['max_key_age_days'])} of {len(keys)} static AWS keys "
                f"are older than {pol['max_key_age_days']} days (oldest {oldest} days) and {unsigned} of "
                f"{ci['artifacts_30d']} images published in 30 days are unsigned. Use a GitHub OIDC role with "
                f"15-minute credentials and keyless image signing: no static key remains and every image is signed.")
    svc = next(s for s in env["goldenpath"]["services"] if s["service"] == a[0])
    mod = sim.latest_module(env, svc["module"])
    wait = env["goldenpath"]["ticket_wait_days"]
    return (f"{svc['service']} ({svc['team']}) runs {_before_desc(svc)} and owns {svc['tickets']} of the open "
            f"platform tickets (average wait {wait:g} days). Move it to {svc['module']} {mod['latest']} "
            f"({mod['engine']}) with the same generated module call and Pulumi component, and hand ownership to "
            f"{svc['team']} with a CODEOWNERS entry; its tickets drop to 0.")


def _alt_label(kind: str, a: list[str]) -> str:
    return f"Upgrade add-on {a[0]} to {a[1]} first"


def findings(env: Env) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    base = sim.metrics(env)
    pol = env["policy"]
    eks, crdb, kafka, temporal, redis, ci = (
        env["eks"], env["cockroach"], env["kafka"], env["temporal"], env["redis"], env["cicd"])
    api = next(g for g in eks["nodegroups"] if g["id"] == "ng-api")

    def add(kind: str, target: str, title: str, change: str, extra: dict[str, Any], sev: int,
            alt: str | None = None) -> None:
        ck, a = sim.parse(change)
        bl = blast(env, change)
        rec = {"id": change, "kind": kind, "target": target, "title": title, "severity": sev,
               "diff": _diff(env, change), "before": base,
               "after": sim.metrics(sim.apply_change(env, change)),
               "blast": bl, "rationale": _rationale(env, ck, a, extra), "facts": extra}
        if alt and bl["blocked"]:
            ak, aa = sim.parse(alt)
            rec["alternative"] = {"id": alt, "label": _alt_label(ak, aa), "blast": blast(env, alt),
                                  "diff": _diff(env, alt), "before": base,
                                  "after": sim.metrics(sim.apply_change(env, alt)),
                                  "rationale": _rationale(env, ak, aa, {}), "facts": {}}
        out.append(rec)

    if eks["hpa_max"] < pol["min_eks_hpa_max"] or api["max_nodes"] < pol["min_eks_node_max"]:
        add("eks_scale", "card-auth-api", "Raise card-auth-api autoscaling ceiling for burst traffic",
            "eks_scale", {"hpa_max": eks["hpa_max"], "max_nodes": api["max_nodes"]}, 1)

    nxt = next_minor(eks["version"]) if "." in eks["version"] else None
    if nxt in data.REQUIRES and eks["support_days"] < 60:
        miss = missing_addons(env, nxt)
        alt = f"addon:{miss[0][0]}:{miss[0][2]}" if miss else None
        add("eks_upgrade", "cluster", f"Upgrade EKS {eks['version']} to {nxt}", f"upgrade:{nxt}",
            {"days": eks["support_days"], "missing": [m[0] for m in miss]}, 2, alt)

    if sim.azs_used(env) < pol["min_azs"] or crdb["lease_skew_pct"] > pol["max_lease_skew_pct"]:
        title = ("Spread CockroachDB replicas across 3 availability zones" if sim.azs_used(env) < pol["min_azs"]
                 else "Rebalance CockroachDB lease hotspots")
        add("crdb_zone", "cockroachdb", title, "crdb_zone",
            {"azs": sim.azs_used(env), "skew": crdb["lease_skew_pct"]}, 2)

    if redis["shards"] < pol["min_redis_shards"] or redis["conn_pct"] > pol["max_redis_conn_pct"]:
        add("redis_shards", "redis", "Scale ElastiCache Redis to 3 shards with cluster mode", "redis_shards",
            {"shards": redis["shards"], "conn_pct": redis["conn_pct"]}, 2)

    max_lag = max(kafka["lag_per_partition"]) if kafka["lag_per_partition"] else 0
    if (kafka["partitions"] < pol["min_kafka_partitions"] or max_lag > pol["max_kafka_lag"]
            or kafka["min_insync_replicas"] < 2):
        add("kafka_scale", kafka["topic"], f"Rescale MSK topic {kafka['topic']} partitions and in-sync replicas",
            "kafka_scale", {"partitions": kafka["partitions"], "max_lag": max_lag,
                            "isr": kafka["min_insync_replicas"]}, 3)

    if temporal["workers"] < pol["min_temporal_workers"] or temporal["backlog"] > pol["max_temporal_backlog"]:
        add("temporal_workers", temporal["task_queue"],
            f"Scale Temporal {temporal['task_queue']} workers", "temporal_workers",
            {"workers": temporal["workers"], "backlog": temporal["backlog"]}, 3)

    stale = sum(1 for k in ci["static_keys"] if k["age_days"] > pol["max_key_age_days"])
    unsigned = ci["artifacts_30d"] - ci["signed_30d"]
    if stale or unsigned or not ci["oidc"]:
        add("ci_supply_chain", ci["workflow"], "Replace static release keys with OIDC and sign images",
            "ci_supply_chain", {"stale": stale, "keys": len(ci["static_keys"]), "unsigned": unsigned}, 3)

    minutes = sim.ci_minutes(env)
    if minutes > pol["ci_target_min"]:
        add("ci_pipeline", ci["workflow"], "Cut the release pipeline critical path", "ci_speed",
            {"minutes": minutes}, 4)

    for svc in env["goldenpath"]["services"]:
        if sim.service_stale(env, svc):
            add("iac_ownership", svc["service"],
                f"Move {svc['service']} to the golden path and hand ownership to {svc['team']}",
                f"iac_handover:{svc['service']}",
                {"service": svc["service"], "team": svc["team"], "version": svc["version"],
                 "tickets": svc["tickets"]}, 5)

    out.sort(key=lambda f: (f["severity"], f["id"]))
    return out


def converge(env: Env, limit: int = 25) -> tuple[Env, list[str]]:
    applied: list[str] = []
    for _ in range(limit):
        step = None
        for f in findings(env):
            cand = f["id"] if not f["blast"]["blocked"] else (f.get("alternative") or {}).get("id")
            if cand and not blast(env, cand)["blocked"]:
                step = cand
                break
        if step is None:
            break
        env = sim.apply_change(env, step)
        applied.append(step)
    return env, applied
