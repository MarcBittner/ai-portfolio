"""Findings, fixes and the proof that the fixes work. All arithmetic, no model."""

from __future__ import annotations

import hashlib
import json
import math

import yaml

from nodeplan.sim import Cluster, simulate

OVERSIZED_BELOW = 0.5
REQUEST_MARGIN = 1.3
MAX_HEADROOM = 8


def _finding(code: str, severity: str, target: str, title: str, evidence: str, fix: str) -> dict:
    return {"id": f"{code}:{target}", "code": code, "severity": severity, "target": target, "title": title, "evidence": evidence, "fix": fix}


def review(cluster: Cluster) -> dict:
    before = simulate(cluster)
    fixed = cluster.model_copy(deep=True)
    findings: list[dict] = []
    changes: list[dict] = []
    pools = {p.name: p for p in fixed.pools}

    def change(kind: str, target: str, field: str, old, new) -> None:
        changes.append({"kind": kind, "target": target, "field": field, "from": old, "to": new})

    for w in fixed.workloads:
        if w.cpu_used_p95 < OVERSIZED_BELOW * w.cpu:
            new = math.ceil(w.cpu_used_p95 * REQUEST_MARGIN * 4) / 4
            findings.append(_finding("OVERSIZED_REQUEST", "medium", w.name, f"{w.name} asks for far more CPU than it uses",
                                     f"requests {w.cpu:g} CPU per pod, p95 use is {w.cpu_used_p95:g}", f"request {new:g} CPU (p95 plus 30%)"))
            change("workload", w.name, "resources.requests.cpu", w.cpu, new)
            w.cpu = new
        if w.pdb_min_available >= w.min_replicas:
            new = w.min_replicas - 1
            findings.append(_finding("PDB_BLOCKS_DRAIN", "medium", w.name, f"{w.name} disruption budget stops the pool from scaling down",
                                     f"minAvailable {w.pdb_min_available} with {w.min_replicas} replicas at the quiet hour: no node holding it can be drained",
                                     f"set minAvailable to {new}"))
            change("workload", w.name, "pdb.minAvailable", w.pdb_min_available, new)
            w.pdb_min_available = new
        pool = pools[w.pool]
        if w.critical and pool.spot:
            safe = next((p for p in fixed.pools if not p.spot and p.vcpu - 0.5 >= w.cpu and p.mem_gb - 2 >= w.mem_gb), None)
            if safe:
                findings.append(_finding("CRITICAL_ON_SPOT", "high", w.name, f"{w.name} is critical and runs only on spot nodes",
                                         f"pool {pool.name} can be reclaimed by the cloud at short notice", f"move to on-demand pool {safe.name}"))
                change("workload", w.name, "nodeSelector.pool", w.pool, safe.name)
                w.pool = safe.name

    sized = simulate(fixed)
    for pool, run in zip(fixed.pools, sized["pools"], strict=True):
        if run["peak_needed"] > pool.max:
            new = run["peak_needed"] + max(1, math.ceil(run["peak_needed"] * 0.2))
            findings.append(_finding("MAX_TOO_LOW", "high", pool.name, f"pool {pool.name} cannot grow to the daily peak",
                                     f"the peak needs {run['peak_needed']} nodes, the maximum is {pool.max}", f"raise max to {new} (peak plus 20%)"))
            change("pool", pool.name, "autoscaling.max", pool.max, new)
            pool.max = new

    sized = simulate(fixed)
    for i, pool in enumerate(fixed.pools):
        pending = sized["pools"][i]["pending_pod_minutes"]
        if not pending:
            continue
        old = pool.headroom_nodes
        for k in range(old + 1, MAX_HEADROOM + 1):
            pool.headroom_nodes = k
            if pool.max >= sized["pools"][i]["peak_needed"] and not simulate(fixed)["pools"][i]["pending_pod_minutes"]:
                findings.append(_finding("SLOW_SCALE_UP", "high", pool.name, f"pool {pool.name} adds nodes too late for the ramp",
                                         f"new nodes take {pool.boot_minutes} minutes, leaving {pending} pod-minutes waiting",
                                         f"keep {k} spare node(s) warm with low-priority placeholder pods"))
                change("pool", pool.name, "overprovisioning.nodes", old, k)
                break
        else:
            pool.headroom_nodes = old

    after = simulate(fixed)
    plan_hash = hashlib.sha256(json.dumps(changes, sort_keys=True).encode()).hexdigest()[:12]
    return {"title": cluster.title, "findings": findings, "changes": changes, "before": before, "after": after, "plan_hash": plan_hash}


def patch(rev: dict) -> str:
    out: dict = {}
    for c in rev["changes"]:
        out.setdefault(f"{c['kind']}/{c['target']}", {})[c["field"]] = c["to"]
    return yaml.safe_dump(out, sort_keys=False) if out else "# no changes\n"


def summary_facts(rev: dict) -> tuple[str, str]:
    b, a = rev["before"], rev["after"]
    names = "; ".join(f["title"] for f in rev["findings"]) or "none"
    facts = (f"Today pods wait {b['pending_pod_minutes']} pod-minutes a day for a node and nodes cost {round(b['cost_usd_day'])} dollars a day. "
             f"With the plan pods wait {a['pending_pod_minutes']} pod-minutes and nodes cost {round(a['cost_usd_day'])} dollars a day. "
             f"Causes: {names}. A person must approve the plan.")
    template = (f"{len(rev['findings'])} finding(s). Pods wait {b['pending_pod_minutes']} pod-minutes a day now and {a['pending_pod_minutes']} with the plan; "
                f"cost goes from ${round(b['cost_usd_day'])} to ${round(a['cost_usd_day'])} a day. Nothing changes without an approver.")
    return facts, template
