from __future__ import annotations

import math

from julius_fleet import sim
from julius_fleet.sim import Cluster


def _pct(vals: list[int], p: float) -> int | None:
    if not vals:
        return None
    s = sorted(vals)
    return s[max(0, math.ceil(p / 100 * len(s)) - 1)]


def slo(c: Cluster) -> dict:
    ok = [s for s in c.starts if s["ok"]]
    failed = [s for s in c.starts if not s["ok"]]
    bad = [s for s in ok if s["ms"] > sim.SLO_TARGET_MS]
    total = len(c.starts)
    bad_n = len(bad) + len(failed)
    allowed = (1 - sim.SLO_OBJECTIVE) * total
    burn = (bad_n / total) / (1 - sim.SLO_OBJECTIVE) if total else 0.0
    by_class = {}
    for cls in sim.CLASSES:
        ms = [s["ms"] for s in ok if s["cls"] == cls]
        by_class[cls] = {"n": len(ms), "p50": _pct(ms, 50), "p95": _pct(ms, 95)}
    ms_all = [s["ms"] for s in ok]
    status = "page" if burn >= 14.4 else ("warn" if burn >= 1 else "ok")
    return {
        "target_ms": sim.SLO_TARGET_MS,
        "objective": sim.SLO_OBJECTIVE,
        "starts": total,
        "warm": sum(1 for s in ok if s["from"] == "warm"),
        "cold": sum(1 for s in ok if s["from"] == "cold"),
        "failed": len(failed),
        "over_target": len(bad),
        "p50": _pct(ms_all, 50),
        "p95": _pct(ms_all, 95),
        "by_class": by_class,
        "burn_rate": round(burn, 2),
        "budget_used_pct": round(100 * bad_n / allowed, 1) if allowed else 0.0,
        "status": status,
        "excluded_rate_limited": sum(r["rate_limited"] for r in c.rejects.values()),
    }


def cost(c: Cluster) -> dict:
    hourly = sum(sim.HOST_USD_HR[v["gpu"]] for v in c.hosts.values())
    factor = 1.0
    if c.spot:
        factor *= sim.SPOT_FACTOR
    if c.rightsize:
        factor *= sim.RIGHTSIZE_COST
    admitted = sum(1 for s in c.starts if s["ok"] and s["kind"] == "start")
    window_h = max(c.now, 300_000) / 3_600_000
    rate = admitted / window_h
    per_1k = hourly * factor / (rate / 1000) if rate else None
    return {
        "fleet_usd_hr_on_demand": round(hourly, 2),
        "factor": round(factor, 3),
        "fleet_usd_hr": round(hourly * factor, 2),
        "sessions_per_hr": round(rate),
        "usd_per_1k_sessions": round(per_1k, 2) if per_1k is not None else None,
        "label": "invented prices; cost per 1k sessions at the rate observed in this run",
    }


def rate_limits(c: Cluster) -> list[dict]:
    out = []
    for t in sim.TENANTS:
        started = sum(1 for s in c.starts if s["tenant"] == t and s["kind"] == "start" and s["ok"])
        out.append({
            "tenant": t,
            "admitted": started,
            "rate_limited": c.rejects[t]["rate_limited"],
            "no_capacity": c.rejects[t]["no_capacity"],
            "tokens": round(c.buckets[t]["tokens"], 1),
            "burst": sim.LIMIT_BURST,
            "refill_per_s": sim.LIMIT_REFILL_PER_S,
        })
    return out


def audit_view(c: Cluster, tenant: str | None, decision: str | None, limit: int = 60) -> dict:
    rows = [
        r for r in c.audit
        if (not tenant or r["tenant"] == tenant) and (not decision or r["decision"] == decision)
    ]
    return {"total": len(c.audit), "matched": len(rows), "rows": list(reversed(rows[-limit:]))}


def _fmt(ms: int | None) -> str:
    if ms is None:
        return "n/a"
    return f"{ms} ms" if ms < 1000 else f"{ms / 1000:.1f} s"


def run_scenario(c: Cluster, name: str) -> str:
    if name == "burst200":
        res = [c.start(sim.TENANTS[i % 3]) for i in range(200)]
        c.advance(30)
        ok = [r["session"] for r in res if r["ok"]]
        warm = sum(1 for s in ok if s["from"] == "warm")
        cold = len(ok) - warm
        limited = sum(1 for r in res if not r["ok"] and r["reason"] == "rate_limited")
        full = sum(1 for r in res if not r["ok"] and r["reason"] == "no_capacity")
        cold_ms = [s["start_ms"] for s in ok if s["from"] == "cold"]
        text = (
            f"Burst of 200 session starts across three tenants: {warm} started warm at "
            f"{sim.WARM_MS} ms, {cold} cold-booted (slowest {_fmt(max(cold_ms, default=None))}), "
            f"{limited} were refused by the fair-use limiter and {full} found no capacity. "
            f"The pool target is {c.pool_target}; a replacement warm sandbox is ready "
            f"{c._boot_ms('python-slim')} ms after each claim."
        )
    elif name == "host-failure":
        busiest = max(
            (h for h, v in c.hosts.items() if v["healthy"]),
            key=lambda h: (c._running(h), h),
        )
        r = c.fail_host(busiest)
        text = (
            f"Host {busiest} failed. {r['moved']} running sessions were rescheduled onto healthy "
            f"hosts, {r['lost']} could not be placed. Its warm sandboxes were discarded and the "
            f"controller refilled the pools on the {sum(1 for v in c.hosts.values() if v['healthy'])} "
            f"remaining hosts."
        )
    elif name == "noisy-tenant":
        res = []
        for i in range(150):
            res.append(c.start("tenant-c"))
            if i < 10:
                res.append(c.start("tenant-a"))
                res.append(c.start("tenant-b"))
        lim = {t: sum(1 for r in res if r["tenant"] == t and not r["ok"]) for t in sim.TENANTS}
        text = (
            f"tenant-c sent 150 starts in one second while tenant-a and tenant-b sent 10 each. "
            f"The per-tenant token bucket (burst {sim.LIMIT_BURST}, refill "
            f"{sim.LIMIT_REFILL_PER_S}/s) refused {lim['tenant-c']} of tenant-c's; tenant-a "
            f"refused {lim['tenant-a']}, tenant-b refused {lim['tenant-b']}."
        )
    else:
        raise ValueError(f"unknown scenario {name}")
    c.last_narration = text
    return text


def _yaml_list(items: list[str], indent: int) -> str:
    pad = " " * indent
    return "\n".join(f"{pad}- {i}" for i in items)


def netpol_yaml(c: Cluster, tenant: str) -> str:
    if not c.isolation:
        return f"# isolation control is OFF: no NetworkPolicy applied in namespace {tenant}\n"
    return (
        "apiVersion: networking.k8s.io/v1\n"
        "kind: NetworkPolicy\n"
        f"metadata:\n  name: {tenant}-default-deny-egress\n  namespace: {tenant}\n"
        "spec:\n  podSelector: {}\n  policyTypes: [Ingress, Egress]\n"
        "  ingress:\n  - from:\n    - podSelector: {}\n"
        "  egress:\n  - to:\n    - podSelector: {}\n"
        "  - to:\n    - namespaceSelector:\n        matchLabels:\n"
        "          kubernetes.io/metadata.name: kube-system\n"
        "    ports:\n    - {protocol: UDP, port: 53}\n"
    )


def cilium_yaml(c: Cluster, tenant: str) -> str:
    if not c.isolation:
        return f"# isolation control is OFF: namespace {tenant} egress is open\n"
    return (
        "apiVersion: cilium.io/v2\n"
        "kind: CiliumNetworkPolicy\n"
        f"metadata:\n  name: {tenant}-fqdn-allow\n  namespace: {tenant}\n"
        "spec:\n  endpointSelector: {}\n  egress:\n  - toFQDNs:\n"
        + "\n".join(f"    - matchName: {d}" for d in sim.EGRESS[tenant])
        + f"\n  egressDeny:\n  - toCIDR: [{sim.METADATA_IP}/32]\n"
    )


def policy_summary(c: Cluster) -> list[dict]:
    return [
        {
            "tenant": t,
            "subnet": sim.SUBNET[t],
            "mode": "default-deny egress" if c.isolation else "OPEN (isolation off)",
            "allow": sim.EGRESS[t] if c.isolation else ["*"],
            "deny": [f"{o} ({sim.SUBNET[o]})" for o in sim.TENANTS if o != t]
            + [sim.METADATA_IP] if c.isolation else [sim.METADATA_IP],
            "netpol": netpol_yaml(c, t),
            "cilium": cilium_yaml(c, t),
        }
        for t in sim.TENANTS
    ]


def export(c: Cluster) -> dict:
    gpu_hosts = sum(1 for v in c.hosts.values() if v["gpu"])
    cpu_hosts = len(c.hosts) - gpu_hosts
    cap = "SPOT" if c.spot else "ON_DEMAND"
    slim_type = "m6i.large" if c.rightsize else "m6i.xlarge"
    helm = (
        "# generated from the scenario config on screen\n"
        "sandboxFleet:\n"
        "  runtimeClasses:\n"
        "    python-slim:\n"
        f"      warmPool: {{target: {c.pool_target}}}\n"
        f"      coldBootMs: {c._boot_ms('python-slim')}\n"
        "    python-gpu:\n"
        f"      warmPool: {{target: {sim.GPU_TARGET}}}\n"
        f"      coldBootMs: {c._boot_ms('python-gpu')}\n"
        f"  reaper: {{idleTimeoutSeconds: {sim.REAPER_IDLE_S}}}\n"
        f"  rateLimit: {{burst: {sim.LIMIT_BURST}, refillPerSecond: {sim.LIMIT_REFILL_PER_S}, "
        "key: tenant}\n"
        f"  isolation: {{defaultDenyEgress: {str(c.isolation).lower()}, blockMetadata: true}}\n"
        f"  slo: {{startupP95Ms: {sim.SLO_TARGET_MS}, objective: {sim.SLO_OBJECTIVE}}}\n"
        "  tenants:\n" + _yaml_list(sim.TENANTS, 4) + "\n"
    )
    tf = (
        "# generated from the scenario config on screen\n"
        'resource "aws_eks_node_group" "sandbox_cpu" {\n'
        '  cluster_name    = var.cluster_name\n  node_group_name = "sandbox-cpu"\n'
        f'  capacity_type   = "{cap}"\n  instance_types  = ["{slim_type}"]\n'
        f"  scaling_config {{ min_size = {cpu_hosts}, desired_size = {cpu_hosts}, max_size = "
        f"{cpu_hosts * 4} }}\n"
        '  labels = { "fleet/runtime-class" = "python-slim" }\n}\n\n'
        'resource "aws_eks_node_group" "sandbox_gpu" {\n'
        '  cluster_name    = var.cluster_name\n  node_group_name = "sandbox-gpu"\n'
        f'  capacity_type   = "{cap}"\n  instance_types  = ["g5.xlarge"]\n'
        f"  scaling_config {{ min_size = {gpu_hosts}, desired_size = {gpu_hosts}, max_size = "
        f"{gpu_hosts * 4} }}\n"
        '  labels = { "fleet/runtime-class" = "python-gpu" }\n}\n\n'
        'resource "helm_release" "sandbox_fleet" {\n'
        '  name  = "sandbox-fleet"\n  chart = "./charts/sandbox-fleet"\n'
        '  values = [file("${path.module}/values.generated.yaml")]\n}\n'
    )
    return {"helm": helm, "terraform": tf}
