"""On-call diagnosis: raw signals go through seven hypothesis tests; exactly one must hold or the result is "unknown: escalate"."""

from __future__ import annotations

CAUSES = {
    "autoscaler_ceiling": "Node group is at its maximum size, so pending pods cannot be scheduled",
    "webhook_timeout": "An admission webhook is too slow and fails closed, blocking deployments",
    "oidc_trust": "A workload-identity trust policy no longer matches the service account",
    "dns_conntrack": "Cluster DNS lookups time out because node connection tracking is full",
    "pdb_blocks_drain": "A disruption budget with no room blocks node drain during an upgrade",
    "noisy_neighbour": "A pod without CPU limits starves its neighbours on the same node",
    "expected_maintenance": "A planned upgrade is draining nodes normally",
}


def _case(cid, label, cluster, alert, signals, events, guided=False):
    return {"id": cid, "label": label, "cluster": cluster, "alert": alert, "signals": signals, "events": events, "guided": guided}


def _base(**kw):
    s = {"pending_pods": 0, "nodegroup_at_max": False, "unschedulable_nodes": 0, "webhook_p99_ms": 40, "webhook_timeout_ms": 10000,
         "webhook_fail_closed": False, "deploy_rejects": 0, "sts_denied_pct": 0, "sa_changed_recent": False, "dns_timeout_pct": 0.1,
         "conntrack_insert_failed": 0, "coredns_cpu_pct": 30, "upgrade_running": False, "pdb_allowed": 3, "drain_stuck_nodes": 0,
         "throttled_pct": 2, "unlimited_neighbour": False, "node_cpu_pct": 55, "p99_latency_ms": 120}
    s.update(kw)
    return s


_SPECS = [
    ("autoscaler_ceiling", "prod-usw2-a", "search-index pods Pending for 20 minutes", {"pending_pods": 14, "nodegroup_at_max": True},
     ["autoscaler: scale-up blocked, node group general-1 at max 40", "scheduler: 0/40 nodes available, insufficient cpu"], True),
    ("autoscaler_ceiling", "prod-use1-a", "edge-gateway rollout stuck at 60%", {"pending_pods": 6, "nodegroup_at_max": True},
     ["autoscaler: node group edge-1 at max 24", "scheduler: 0/24 nodes available, insufficient memory"], False),
    ("webhook_timeout", "prod-use1-a", "Deploys failing with webhook errors", {"webhook_p99_ms": 9400, "webhook_fail_closed": True, "deploy_rejects": 31},
     ["apiserver: Internal error: failed calling webhook policy.example: context deadline exceeded", "webhook pod policy-0: p99 9.4s"], True),
    ("webhook_timeout", "prod-euw1-a", "Namespace creation hangs", {"webhook_p99_ms": 8800, "webhook_fail_closed": True, "deploy_rejects": 12},
     ["apiserver: failed calling webhook quota.example: timeout", "webhook pod quota-1: p99 8.8s"], False),
    ("oidc_trust", "prod-use1-b", "billing-sync cannot read its bucket", {"sts_denied_pct": 96, "sa_changed_recent": True},
     ["sts: AssumeRoleWithWebIdentity denied: subject does not match trust policy", "deploy: service account billing-sync renamed to billing-sync-v2"], True),
    ("oidc_trust", "prod-usw2-a", "report-batch jobs fail on credentials", {"sts_denied_pct": 88, "sa_changed_recent": True},
     ["sts: AssumeRoleWithWebIdentity denied: audience mismatch", "deploy: namespace report moved to reports"], False),
    ("dns_conntrack", "prod-use1-a", "Intermittent timeouts to internal services", {"dns_timeout_pct": 6.5, "conntrack_insert_failed": 4200},
     ["kernel: nf_conntrack: table full, dropping packet", "coredns: i/o timeout resolving vault-sync.svc"], True),
    ("dns_conntrack", "prod-euw1-a", "Sporadic 5s delays on first request", {"dns_timeout_pct": 3.2, "conntrack_insert_failed": 900},
     ["kernel: nf_conntrack: table full, dropping packet", "coredns: i/o timeout"], False),
    ("pdb_blocks_drain", "prod-use1-b", "Upgrade wave stuck draining nodes",
     {"upgrade_running": True, "pdb_allowed": 0, "drain_stuck_nodes": 3}, ["upgrade: node ip-10-0-3-17 drain waiting 41m", "eviction: cannot evict pod sso-bridge-0: disruption budget allows 0"], True),
    ("pdb_blocks_drain", "dr-usw2", "DR cluster upgrade has not progressed", {"upgrade_running": True, "pdb_allowed": 0, "drain_stuck_nodes": 1},
     ["upgrade: node ip-10-4-1-9 drain waiting 55m", "eviction: cannot evict pod replica-warm-0: disruption budget allows 0"], False),
    ("noisy_neighbour", "prod-usw2-a", "Latency spike on search-index with normal traffic",
     {"throttled_pct": 41, "unlimited_neighbour": True, "node_cpu_pct": 96, "p99_latency_ms": 860},
     ["node ip-10-2-8-4: cpu 96%", "pod report-batch-7 has no cpu limit and uses 31 cores"], True),
    ("noisy_neighbour", "prod-use1-a", "audit-pipeline slow on one node", {"throttled_pct": 33, "unlimited_neighbour": True, "node_cpu_pct": 93, "p99_latency_ms": 540},
     ["node ip-10-0-9-2: cpu 93%", "pod ci-cache-3 has no cpu limit and uses 22 cores"], False),
    ("expected_maintenance", "prod-usw2-a", "Nodes cordoned and pods evicted", {"upgrade_running": True, "pdb_allowed": 2, "drain_stuck_nodes": 0},
     ["upgrade: wave 3 started, node ip-10-2-1-3 drained in 4m", "eviction: all evictions succeeded"], True),
    ("expected_maintenance", "prod-euw1-a", "Pod restarts across several services", {"upgrade_running": True, "pdb_allowed": 1, "drain_stuck_nodes": 0},
     ["upgrade: wave 2 started, node ip-10-3-4-6 drained in 6m", "eviction: all evictions succeeded"], False),
]
CASES = {f"INC-{n}": _case(f"INC-{n}", s[0], s[1], s[2], _base(**s[3]), s[4], s[5]) for n, s in enumerate(_SPECS, 201)}

TESTS = {
    "autoscaler_ceiling": (lambda s: s["pending_pods"] > 0 and s["nodegroup_at_max"] and s["unschedulable_nodes"] == 0, ["pending_pods", "nodegroup_at_max"]),
    "webhook_timeout": (lambda s: s["webhook_fail_closed"] and s["webhook_p99_ms"] > 0.8 * s["webhook_timeout_ms"] and s["deploy_rejects"] > 0,
                        ["webhook_p99_ms", "webhook_fail_closed", "deploy_rejects"]),
    "oidc_trust": (lambda s: s["sts_denied_pct"] > 50 and s["sa_changed_recent"], ["sts_denied_pct", "sa_changed_recent"]),
    "dns_conntrack": (lambda s: s["dns_timeout_pct"] > 2 and s["conntrack_insert_failed"] > 0 and s["coredns_cpu_pct"] < 70,
                      ["dns_timeout_pct", "conntrack_insert_failed", "coredns_cpu_pct"]),
    "pdb_blocks_drain": (lambda s: s["upgrade_running"] and s["drain_stuck_nodes"] > 0 and s["pdb_allowed"] == 0,
                         ["upgrade_running", "drain_stuck_nodes", "pdb_allowed"]),
    "noisy_neighbour": (lambda s: s["throttled_pct"] > 25 and s["unlimited_neighbour"] and s["node_cpu_pct"] > 90,
                        ["throttled_pct", "unlimited_neighbour", "node_cpu_pct"]),
    "expected_maintenance": (lambda s: s["upgrade_running"] and s["drain_stuck_nodes"] == 0 and s["pdb_allowed"] > 0, ["upgrade_running", "drain_stuck_nodes", "pdb_allowed"]),
}

ACTIONS = {
    "autoscaler_ceiling": ("raise_nodegroup_max", "Raise the node group maximum", {"from": 40, "to": 56, "cap": 64}, "platform-oncall"),
    "webhook_timeout": ("scale_webhook", "Scale the webhook deployment to 4 replicas", {"from": 2, "to": 4}, "platform-oncall"),
    "oidc_trust": ("update_trust_policy", "Update the role trust policy to the new service account subject", {"role": "tenant-role"}, "security-oncall"),
    "dns_conntrack": ("enable_nodelocal_dns", "Enable the node-local DNS cache daemonset", {}, "platform-oncall"),
    "pdb_blocks_drain": ("pause_wave", "Pause the upgrade wave and ask the tenant to relax the disruption budget", {}, "platform-oncall"),
    "noisy_neighbour": ("set_cpu_limits", "Open a change to set CPU limits on the offending deployment", {}, "platform-oncall"),
}


def ref(key: str) -> str:
    return f"signal:{key}"


def resolve(case: dict, r: str) -> dict | None:
    kind, _, key = r.partition(":")
    if kind == "signal" and key in case["signals"]:
        return {"ref": r, "value": case["signals"][key]}
    if kind == "event" and key.isdigit() and int(key) < len(case["events"]):
        return {"ref": r, "value": case["events"][int(key)]}
    return None


def investigate(case: dict) -> dict:
    s = case["signals"]
    hyps = []
    for cause, (test, keys) in TESTS.items():
        hyps.append({"cause": cause, "title": CAUSES[cause], "supported": bool(test(s)), "evidence": [ref(k) for k in keys]})
    hits = [h for h in hyps if h["supported"]]
    if len(hits) == 1:
        cause = hits[0]["cause"]
        action = ACTIONS.get(cause)
        return {"cause": cause, "cause_title": CAUSES[cause], "evidence": hits[0]["evidence"] + [f"event:{i}" for i in range(len(case["events"]))],
                "hypotheses": hyps, "action": None if action is None else {"kind": action[0], "label": action[1], "args": dict(action[2]), "approver": action[3]}}
    return {"cause": "unknown", "cause_title": "No single cause is supported: escalate to a human", "evidence": [], "hypotheses": hyps, "action": None}


def findings(case: dict) -> list[str]:
    s = case["signals"]
    return [f"{k.replace('_', ' ')} = {v}" for k, v in s.items() if v not in (0, False) and k in {x for _, ks in TESTS.values() for x in ks}] + case["events"]


def template(case: dict, res: dict) -> str:
    if res["cause"] == "unknown":
        return "No single cause is supported by the signals. Escalate to a human."
    return f"{res['cause_title']}. Evidence: " + "; ".join(case["events"][:2]) + "."


def facts(case: dict, res: dict) -> str:
    return f"cause: {res['cause_title']}. " + " ".join(case["events"]) + " " + " ".join(findings(case))
