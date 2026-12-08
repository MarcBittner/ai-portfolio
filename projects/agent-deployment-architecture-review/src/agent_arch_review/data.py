"""Synthetic customer engagements. Every name, host and trace is fictional."""

from __future__ import annotations

import copy
import random
from typing import Any


def good_values(name: str) -> dict[str, Any]:
    return {
        "replicaCount": 3,
        "image": {"repository": f"registry.example.invalid/{name}/agent-server", "tag": "1.8.2"},
        "resources": {
            "requests": {"cpu": "500m", "memory": "1Gi"},
            "limits": {"cpu": "2", "memory": "2Gi"},
        },
        "autoscaling": {
            "enabled": True,
            "minReplicas": 3,
            "maxReplicas": 12,
            "targetCPUUtilizationPercentage": 65,
        },
        "podDisruptionBudget": {"enabled": True, "minAvailable": 2},
        "topologySpreadConstraints": [
            {
                "maxSkew": 1,
                "topologyKey": "topology.kubernetes.io/zone",
                "whenUnsatisfiable": "DoNotSchedule",
            }
        ],
        "probes": {"liveness": {"path": "/ok"}, "readiness": {"path": "/ok"}},
        "ingress": {"tls": {"enabled": True, "secretName": f"{name}-tls"}},
        "auth": {
            "sso": {"enabled": True, "issuer": "https://idp.example.invalid"},
            "rbac": {"enabled": True},
        },
        "secrets": {"existingSecret": f"{name}-secrets"},
        "env": {"LOG_LEVEL": "info"},
        "checkpointer": {"type": "postgres", "dsnSecretRef": f"{name}-pg"},
        "otel": {"enabled": True, "endpoint": "http://otel-collector:4317", "prometheusScrape": True},
        "ci": {
            "evalGates": [
                {"check": "AGT-TOOL-ERR", "metric": "unhandled_tool_error_rate", "op": "<", "threshold": 0.02},
                {"check": "AGT-RAG", "metric": "empty_retrieval_rate", "op": "<", "threshold": 0.10},
            ]
        },
    }


def good_infra() -> dict[str, Any]:
    return {
        "cloud": "aws",
        "cluster": "eks",
        "node_pool_zones": 3,
        "db": {
            "engine": "postgres",
            "multi_az": True,
            "backup_retention_days": 14,
            "restore_tested": True,
        },
        "secondary_region": "us-west-2",
        "idp_issuer": "https://idp.example.invalid",
        "otel_collector": "http://otel-collector:4317",
    }


def good_agent() -> dict[str, Any]:
    return {
        "framework": "langgraph",
        "eval_cases": 240,
        "eval_in_ci": True,
        "prompt_versions_compared": True,
        "latency_budget_ms": 9000,
        "memory": "thread checkpoints + long-term store",
    }


def make_traces(
    seed: int,
    n: int = 60,
    *,
    tool_err: float = 0.0,
    handled: bool = True,
    loops: float = 0.0,
    base_ms: int = 4200,
    empty_retrieval: float = 0.0,
    thread_lost: float = 0.0,
) -> list[dict[str, Any]]:
    rng = random.Random(seed)
    out = []
    for i in range(n):
        spans = []
        replica = rng.randrange(3)
        t = {"id": f"t-{i:03d}", "replica": replica, "outcome": "ok", "spans": spans}
        if thread_lost and i > 0 and rng.random() < thread_lost:
            spans.append(
                {"id": f"t-{i:03d}.s0", "kind": "checkpoint", "name": "load_thread", "ms": 12,
                 "status": "error", "error": "thread_not_found", "handled": False}
            )
            t["outcome"] = "error"
            t["ms"] = 40
            out.append(t)
            continue
        spans.append({"id": f"t-{i:03d}.s0", "kind": "llm", "name": "plan", "ms": rng.randint(900, 1600), "status": "ok"})
        hits = 0 if rng.random() < empty_retrieval else rng.randint(2, 6)
        spans.append({"id": f"t-{i:03d}.s1", "kind": "retriever", "name": "kb_search", "ms": rng.randint(80, 240), "status": "ok", "hits": hits})
        failed = rng.random() < tool_err
        spans.append(
            {"id": f"t-{i:03d}.s2", "kind": "tool", "name": "crm_lookup", "ms": rng.randint(300, 1800),
             "status": "error" if failed else "ok", "handled": handled if failed else True,
             **({"error": "upstream_timeout"} if failed else {})}
        )
        if loops and i % round(1 / loops) == 3:
            for k in range(3, 9):
                spans.append({"id": f"t-{i:03d}.s{k}", "kind": "llm", "name": "replan", "ms": 700, "status": "ok"})
            t["outcome"] = "recursion_limit"
        else:
            spans.append({"id": f"t-{i:03d}.s3", "kind": "llm", "name": "answer", "ms": rng.randint(1100, 2400), "status": "ok"})
        t["ms"] = sum(s["ms"] for s in spans) + rng.randint(0, base_ms // 2)
        out.append(t)
    return out


def _c(cid: str, name: str, summary: str, notes: list[str], values: dict, infra: dict,
       agent: dict, traces: list, seeded: list[str], blocked: bool) -> dict[str, Any]:
    return {
        "id": cid, "name": name, "summary": summary,
        "notes": [{"id": f"N{i + 1}", "text": t} for i, t in enumerate(notes)],
        "values": values, "infra": infra, "agent": agent, "traces": traces,
        "labels": {"defects": sorted(seeded), "blocked": blocked},
    }


def _harborline() -> dict[str, Any]:
    v = good_values("harborline")
    v["podDisruptionBudget"]["enabled"] = False
    v["ci"]["evalGates"] = []
    ag = good_agent()
    ag["eval_in_ci"] = False
    ag["prompt_versions_compared"] = False
    return _c(
        "harborline", "Harborline Freight (fictional)",
        "EKS, three zones, support-triage agent on LangGraph. Mostly sound; no eval gate and handled-badly tool errors.",
        ["Support-triage agent handles 18k conversations a week; the CRM lookup times out under month-end load.",
         "Prompt changes are shipped by the support team directly, no comparison against a test set.",
         "Platform team runs Terraform and Helm through a GitOps pipeline."],
        v, good_infra(), ag, make_traces(11, tool_err=0.12, handled=False),
        ["INF-PDB", "AGT-EVAL-GATE", "AGT-PROMPT-AB", "AGT-TOOL-ERR"], False)


def _ridgeview() -> dict[str, Any]:
    v = good_values("ridgeview")
    v["replicaCount"] = 3
    v["autoscaling"] = {"enabled": False}
    v["topologySpreadConstraints"] = []
    v["checkpointer"] = {"type": "memory"}
    v["secrets"] = {}
    v["env"] = {"LOG_LEVEL": "debug", "OPENAI_API_KEY": "sk-example-not-a-real-key"}
    v["ingress"] = {"tls": {"enabled": False}}
    v["auth"] = {"sso": {"enabled": False}, "rbac": {"enabled": False}}
    v["otel"] = {"enabled": False}
    infra = good_infra()
    infra.update({"cloud": "gcp", "cluster": "gke", "node_pool_zones": 1, "secondary_region": None,
                  "idp_issuer": None, "otel_collector": None})
    infra["db"] = {"engine": "postgres", "multi_az": False, "backup_retention_days": 1, "restore_tested": False}
    ag = good_agent()
    ag["eval_cases"] = 12
    ag["eval_in_ci"] = False
    ag["prompt_versions_compared"] = False
    v["ci"] = {"evalGates": []}
    return _c(
        "ridgeview", "Ridgeview Clinics (fictional)",
        "GKE, single-zone node pool, in-memory thread state behind three replicas, API key in the values file.",
        ["Intake agent drafts visit summaries; clinicians report that a conversation sometimes starts over mid-way.",
         "The cluster was stood up by hand last spring, one node pool in us-central1-a.",
         "A shared API key is pasted into the Helm values by whoever deploys.",
         "Single region only; the database has a daily snapshot kept for one day."],
        v, infra, ag, make_traces(23, thread_lost=0.22, tool_err=0.05, handled=True, loops=0.05,
                                   empty_retrieval=0.15, base_ms=24000),
        ["INF-ZONES", "INF-HPA", "INF-DB-HA", "INF-DB-BACKUP", "INF-DR", "SEC-SECRETS",
         "SEC-SSO-RBAC", "SEC-TLS", "OBS-TELEMETRY", "AGT-CKPT", "AGT-EVAL-GATE", "AGT-PROMPT-AB",
         "AGT-LOOP", "AGT-LATENCY", "AGT-RAG"], True)


def _meridian() -> dict[str, Any]:
    v = good_values("meridian")
    v["autoscaling"] = {"enabled": False}
    v["replicaCount"] = 2
    v["resources"] = {}
    v["probes"] = {}
    v["ci"]["evalGates"] = []
    infra = good_infra()
    infra.update({"cloud": "azure", "cluster": "aks", "secondary_region": None})
    infra["db"]["backup_retention_days"] = 3
    infra["db"]["restore_tested"] = False
    ag = good_agent()
    ag["eval_cases"] = 30
    return _c(
        "meridian", "Meridian Lending (fictional)",
        "AKS, three zones, document-QA agent with RAG. Fixed replica count, empty retrievals, thin backups.",
        ["Underwriters ask questions over policy PDFs; answers sometimes say nothing was found for terms that are in the documents.",
         "Replica count was set to two during the pilot and never revisited.",
         "Backups run nightly, retained three days; nobody has restored one."],
        v, infra, ag, make_traces(37, empty_retrieval=0.34, tool_err=0.01),
        ["INF-REPLICAS", "INF-HPA", "INF-RES", "INF-PROBES", "INF-DB-BACKUP", "INF-DR",
         "AGT-EVAL-GATE", "AGT-RAG"], False)


CUSTOMERS: dict[str, dict[str, Any]] = {c["id"]: c for c in (_harborline(), _ridgeview(), _meridian())}


def get_customer(cid: str) -> dict[str, Any]:
    return copy.deepcopy(CUSTOMERS[cid])


def customer_summary(c: dict[str, Any]) -> dict[str, Any]:
    return {"id": c["id"], "name": c["name"], "summary": c["summary"], "traces": len(c["traces"])}
