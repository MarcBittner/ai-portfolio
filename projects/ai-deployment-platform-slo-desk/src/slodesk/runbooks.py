"""Runbook sections and a small BM25 index over them."""
from __future__ import annotations

import math
import re
from collections import Counter


def _a(kind, title, mutating, detail):
    return {"kind": kind, "title": title, "mutating": mutating, "detail": detail}


RUNBOOKS = [
    {"id": "RB-DEPLOY/1", "title": "Bad release: roll back through ArgoCD",
     "text": "Errors and latency step up within minutes of an ArgoCD sync, often with GPU memory growth, pod restarts and XID or OOM "
             "kills on the new model-server image. Compare the new revision with the last healthy one, pause auto-sync, then roll "
             "the application back to the previous revision. Keep the bad revision for the postmortem.",
     "actions": [_a("check_canary", "Compare error rate of the new revision against the previous one", False, "read-only query"),
                 _a("pause_sync", "Pause ArgoCD auto-sync for the application", True, "argocd app set --sync-policy none"),
                 _a("rollback", "Roll back to the previous healthy revision", True, "argocd app rollback")]},
    {"id": "RB-CAP/1", "title": "GPU pool saturation: add capacity or shed load",
     "text": "GPU utilisation above 95 percent with rising request rate, pending pods and latency, and the autoscaler already at its "
             "maximum, means demand outgrew the pool. No recent deploy. Add GPU nodes to the pool and enable load shedding for "
             "low-priority traffic until the new nodes are Ready.",
     "actions": [_a("check_queue", "Read the inference queue depth and pending pods", False, "read-only query"),
                 _a("scale_gpu_pool", "Add 4 GPU nodes to gpu-pool-a", True, "terraform apply -target=gpu_pool_a (node_count 12 to 16)"),
                 _a("load_shed", "Enable load shedding for batch priority traffic", True, "feature flag batch_shed=on")]},
    {"id": "RB-DEP/1", "title": "External chain RPC provider degraded: fail over",
     "text": "RPC block lag or slot lag grows, peer count collapses and the proxy error rate rises while our own compute, pods and "
             "other services are healthy, and the provider status page reports an incident. Fail the route over to the secondary "
             "provider and keep archive reads on the self-hosted node.",
     "actions": [_a("check_provider", "Read provider status and peer counts", False, "read-only query"),
                 _a("rpc_failover", "Fail the RPC route over to the secondary provider", True, "route weight primary 0, secondary 100")]},
    {"id": "RB-ALERT/1", "title": "Burn-rate pages: multi-window rule and noisy alerts",
     "text": "A page from a single 5-minute window can fire on a one or two minute spike that has already cleared. The page should "
             "need both the 5-minute and 30-minute windows over threshold. If the long window never burned and the series is back to "
             "normal, take no action, close the page and file the alert-tuning ticket.",
     "actions": [_a("tune_alert", "File a ticket to move the rule to 5m and 30m windows", False, "ticket only, no production change")]},
    {"id": "RB-DRIFT/1", "title": "Configuration drift: live state differs from Git",
     "text": "A manual change outside GitOps, such as a kubectl edit of an autoscaler limit, followed by an ArgoCD OutOfSync alert, "
             "while traffic is normal and no release shipped. Latency rises because capacity was cut. Re-sync the application from "
             "Git to restore the declared state and open a change to codify any intended edit.",
     "actions": [_a("diff_live", "Diff live objects against Git", False, "argocd app diff"),
                 _a("argocd_sync", "Sync the application from Git to restore declared state", True, "argocd app sync inference-gw")]},
    {"id": "RB-MAINT/1", "title": "Planned maintenance: alerts inside an approved window",
     "text": "Node NotReady and pending pod alerts that fall inside an approved change window, with error rates unaffected because "
             "traffic was rerouted, are expected. Confirm the change ticket and the window end, take no action, and silence the "
             "alert until the window closes.",
     "actions": []},
    {"id": "RB-NODE/2", "title": "GPU node XID errors and thermal throttling",
     "text": "XID 31 or 79 errors, ECC counts and temperatures above 85 C on one node: cordon the node, drain workloads and open a "
             "hardware ticket. A single temperature sample that clears is a sensor blip.",
     "actions": [_a("cordon_node", "Cordon the node", True, "kubectl cordon")]},
    {"id": "RB-DB/1", "title": "Postgres connection saturation",
     "text": "Connection usage above 85 percent: look for a leaking client, raise pgbouncer pool limits, kill idle in transaction "
             "sessions.", "actions": []},
    {"id": "RB-REDIS/1", "title": "Redis latency",
     "text": "Command latency above 5 ms: check slowlog, big keys, persistence fork pauses and eviction.", "actions": []},
    {"id": "RB-SLO/1", "title": "Error budget policy",
     "text": "Every service has a tier with an availability objective over 30 days. When the budget is over its policy threshold, "
             "risky changes freeze. A postmortem is required when more than 10 percent of a budget is spent in one incident.",
     "actions": []},
    {"id": "RB-ONCALL/1", "title": "Paging policy and escalation",
     "text": "Page only for symptoms that burn budget fast. Everything else is a ticket. The primary has 5 minutes to acknowledge, "
             "then the page escalates to the secondary. Incident bonus is paid per page outside working hours.",
     "actions": []},
    {"id": "RB-K8S/1", "title": "Pods pending and scheduling failures",
     "text": "Pending pods with insufficient GPU resources: check node pool capacity, taints and quotas before scaling.", "actions": []},
]
BY_ID = {r["id"]: r for r in RUNBOOKS}

_tok = lambda s: re.findall(r"[a-z0-9]+", s.lower())  # noqa: E731
_DOCS = [_tok(r["title"] + " " + r["title"] + " " + r["text"]) for r in RUNBOOKS]
_AVG = sum(map(len, _DOCS)) / len(_DOCS)
_DF = Counter(w for d in _DOCS for w in set(d))


def search(query: str, k: int = 3) -> list[dict]:
    q = _tok(query)
    scored = []
    for r, d in zip(RUNBOOKS, _DOCS, strict=True):
        tf = Counter(d)
        s = 0.0
        for w in q:
            if w in tf:
                idf = math.log(1 + (len(RUNBOOKS) - _DF[w] + 0.5) / (_DF[w] + 0.5))
                s += idf * tf[w] * 2.2 / (tf[w] + 1.2 * (0.25 + 0.75 * len(d) / _AVG))
        if s > 0:
            scored.append({"id": r["id"], "title": r["title"], "text": r["text"], "score": round(s, 3)})
    return sorted(scored, key=lambda x: -x["score"])[:k]
