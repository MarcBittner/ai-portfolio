from __future__ import annotations

import copy
import math

from drainplan import schedule
from drainplan.fleet import Node, Workload

MAX_WAVE = 3


def min_available(w: Workload) -> int:
    if w.priority <= 2:
        return 0
    return math.ceil(w.replicas * 0.75)


def pdb(w: Workload) -> dict:
    return {"workload": w.id, "replicas": w.replicas, "min_available": min_available(w),
            "yaml": (f"apiVersion: policy/v1\nkind: PodDisruptionBudget\nmetadata:\n  name: {w.id}\nspec:\n"
                     f"  minAvailable: {min_available(w)}\n  selector:\n    matchLabels:\n      app: {w.id}\n")}


def simulate(nodes: list[Node], wls: list[Workload], ids: list[str]) -> dict:
    scratch = copy.deepcopy(nodes)
    schedule.place(scratch, wls)
    before = {w.id: sum(1 for n in scratch for p in n.pods if p.startswith(w.id + "-")) for w in wls}
    evicted = sorted(p for n in scratch if n.id in ids for p in n.pods)
    for n in scratch:
        if n.id in ids:
            n.state = "draining"
    res = schedule.place(scratch, wls)
    rows = []
    for w in wls:
        after = w.replicas - sum(1 for u in res["unplaced"] if u["workload"] == w.id)
        ok = after >= min_available(w)
        rows.append({"workload": w.id, "before": before[w.id], "after": after, "min_available": min_available(w),
                     "ok": ok, "reason": next((u["reason"] for u in res["unplaced"] if u["workload"] == w.id), "")})
    return {"nodes": ids, "evicted_pods": evicted, "workloads": rows, "safe": all(r["ok"] for r in rows),
            "violations": [r["workload"] for r in rows if not r["ok"]], "metrics": res["metrics"]}


def plan_waves(nodes: list[Node], wls: list[Workload], ids: list[str]) -> dict:
    waves: list[list[str]] = []
    cur: list[str] = []
    refused: list[str] = []
    for i in ids:
        if len(cur) < MAX_WAVE and simulate(nodes, wls, cur + [i])["safe"]:
            cur.append(i)
            continue
        if cur:
            waves.append(cur)
        cur = [i]
        if not simulate(nodes, wls, cur)["safe"]:
            refused.append(i)
            cur = []
    if cur:
        waves.append(cur)
    out = []
    for n, w in enumerate(waves, 1):
        s = simulate(nodes, wls, w)
        cmds = [f"kubectl cordon {i}\nkubectl drain {i} --ignore-daemonsets --delete-emptydir-data --timeout=300s" for i in w]
        out.append({"wave": n, "nodes": w, "safe": s["safe"], "evicted": len(s["evicted_pods"]),
                    "utilization_pct": s["metrics"]["utilization_pct"], "commands": "\n".join(cmds)})
    return {"requested": len(ids), "waves": out, "refused": refused,
            "one_big_batch": simulate(nodes, wls, ids)}
