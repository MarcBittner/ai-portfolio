"""Remediation plan, generated Helm values, and the validator that decides 'ready'."""

from __future__ import annotations

import copy
from typing import Any

import yaml

from .assess import ZONE_KEY, assess, literal_secrets, note_risks, owner_for

ACTIONS: dict[str, tuple[str, float, str]] = {
    "INF-ZONES": ("Add node pools in three zones and a zone topology spread", 3, "terraform plan shows 3 zones; scheduler places replicas in 3 zones"),
    "INF-REPLICAS": ("Raise the minimum to three replicas", 0.5, "helm template renders >= 3 replicas"),
    "INF-HPA": ("Enable autoscaling on CPU", 0.5, "load test at 2x month-end holds p95 inside budget"),
    "INF-PDB": ("Add a pod disruption budget (minAvailable 2)", 0.5, "kubectl drain of one node keeps the service up"),
    "INF-RES": ("Set memory and CPU requests and limits", 0.5, "no OOMKilled in a 24 h soak"),
    "INF-PROBES": ("Add liveness and readiness probes", 0.5, "rolling update shows zero failed requests"),
    "INF-DB-HA": ("Move the database to a multi-AZ deployment", 3, "failover drill: recovery under 5 minutes"),
    "INF-DB-BACKUP": ("Retain 14 days of backups and restore one into a scratch instance", 2, "restore drill passes and the time is recorded"),
    "INF-DR": ("Stand up a secondary region with replicated data and a runbook", 8, "region failover game-day completed"),
    "SEC-SECRETS": ("Move secrets to a Kubernetes secret and rotate the exposed key", 1, "secret scan of the repo and values is clean; old key revoked"),
    "SEC-SSO-RBAC": ("Wire SSO (OIDC) and role-based access", 3, "unauthenticated request returns 401; viewer role cannot deploy"),
    "SEC-TLS": ("Terminate TLS at the ingress", 0.5, "plain HTTP redirects; certificate not expiring within 30 days"),
    "OBS-TELEMETRY": ("Export traces and metrics to the existing collector", 1.5, "a dashboard shows p95 latency and tool error rate per agent"),
    "AGT-CKPT": ("Store thread state in Postgres so any replica can resume a thread", 2, "kill a replica mid-conversation: the thread resumes, zero thread_not_found"),
    "AGT-EVAL-GATE": ("Build a 50+ case eval set, run it in CI, block releases on it", 5, "eval pass rate >= 90% on the labelled set before every release"),
    "AGT-PROMPT-AB": ("Compare each prompt change against the eval set before release", 1, "release note carries the old-versus-new eval row"),
    "AGT-TOOL-ERR": ("Add timeout, retry with backoff and a fallback answer to tool calls", 2, "unhandled tool error rate under 2% on replayed traces"),
    "AGT-LOOP": ("Add a step budget and a loop-breaker that hands off", 1.5, "recursion-limit rate under 1% on replayed traces"),
    "AGT-LATENCY": ("Trim the longest spans: parallel tool calls, shorter prompts", 3, "p95 inside the latency budget on replayed traces"),
    "AGT-RAG": ("Fix chunking and query rewriting; log empty retrievals", 4, "empty retrieval rate under 10% on a labelled question set"),
}

GATES: dict[str, dict[str, Any]] = {
    "AGT-TOOL-ERR": {"metric": "unhandled_tool_error_rate", "op": "<", "threshold": 0.02},
    "AGT-LOOP": {"metric": "recursion_limit_rate", "op": "<", "threshold": 0.01},
    "AGT-LATENCY": {"metric": "p95_ms", "op": "<=", "threshold": 9000},
    "AGT-RAG": {"metric": "empty_retrieval_rate", "op": "<", "threshold": 0.10},
    "AGT-EVAL-GATE": {"metric": "eval_pass_rate", "op": ">=", "threshold": 0.90},
    "AGT-PROMPT-AB": {"metric": "prompt_ab_regressions", "op": "==", "threshold": 0},
}

SEV_ORDER = {"high": 0, "medium": 1, "low": 2}
PHASE = {"high": "Week 1", "medium": "Weeks 2-3", "low": "Week 4"}

TERRAFORM_ZONES = """# modules/gke-node-pool/main.tf
resource "google_container_node_pool" "agent" {
  node_locations = ["us-central1-a", "us-central1-b", "us-central1-c"]
  autoscaling { min_node_count = 1  max_node_count = 4 }   # per zone
}"""


def build_plan(c: dict[str, Any]) -> dict[str, Any]:
    rep = assess(c["values"], c["infra"], c["agent"], c["traces"])
    tasks = []
    for f in sorted(rep["failed"], key=lambda r: (SEV_ORDER[r["severity"]], r["id"])):
        action, days, gate = ACTIONS[f["id"]]
        tasks.append({
            "id": f"T-{f['id']}", "check": f["id"], "title": action, "owner": owner_for(f["id"]),
            "days": days, "phase": PHASE[f["severity"]], "severity": f["severity"],
            "eval_gate": gate, "why": f["detail"], "sources": f["evidence"],
        })
    risks = [
        {"severity": f["severity"], "text": f["detail"], "sources": f["evidence"], "check": f["id"]}
        for f in rep["failed"]
    ] + note_risks(c["notes"])
    risks.sort(key=lambda r: SEV_ORDER[r["severity"]])
    return {
        "customer": c["id"], "score": rep["score"], "domains": rep["domains"], "checks": rep["checks"],
        "stats": rep["stats"], "tasks": tasks, "risks": risks,
        "total_days": sum(t["days"] for t in tasks),
    }


def remediate(c: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    v = copy.deepcopy(c["values"])
    infra, applied = c["infra"], []
    rep = assess(c["values"], infra, c["agent"], c["traces"])
    failed = {f["id"] for f in rep["failed"]}

    if "INF-REPLICAS" in failed:
        v["replicaCount"] = 3
        applied.append("replicaCount: 3")
    if "INF-HPA" in failed:
        v["autoscaling"] = {"enabled": True, "minReplicas": 3, "maxReplicas": 12, "targetCPUUtilizationPercentage": 65}
        applied.append("autoscaling: 3 to 12 replicas at 65% CPU")
    if "INF-REPLICAS" in failed and "INF-HPA" not in failed and (v.get("autoscaling") or {}).get("enabled"):
        v["autoscaling"]["minReplicas"] = 3
    if "INF-PDB" in failed:
        v["podDisruptionBudget"] = {"enabled": True, "minAvailable": 2}
        applied.append("podDisruptionBudget: minAvailable 2")
    if "INF-ZONES" in failed:
        v["topologySpreadConstraints"] = [{"maxSkew": 1, "topologyKey": ZONE_KEY, "whenUnsatisfiable": "DoNotSchedule"}]
        applied.append("topologySpreadConstraints: spread by zone")
    if "INF-RES" in failed:
        v["resources"] = {"requests": {"cpu": "500m", "memory": "1Gi"}, "limits": {"cpu": "2", "memory": "2Gi"}}
        applied.append("resources: 1Gi/2Gi memory, 500m/2 CPU")
    if "INF-PROBES" in failed:
        v["probes"] = {"liveness": {"path": "/ok"}, "readiness": {"path": "/ok"}}
        applied.append("probes: /ok")
    if "SEC-SECRETS" in failed:
        for k in literal_secrets(v):
            v["env"].pop(k)
            applied.append(f"env.{k}: removed from values (rotate the key)")
        v["secrets"] = {"existingSecret": f"{c['id']}-secrets"}
    if "SEC-TLS" in failed:
        v["ingress"] = {"tls": {"enabled": True, "secretName": f"{c['id']}-tls"}}
        applied.append("ingress.tls: on")
    if "SEC-SSO-RBAC" in failed and infra.get("idp_issuer"):
        v["auth"] = {"sso": {"enabled": True, "issuer": infra["idp_issuer"]}, "rbac": {"enabled": True}}
        applied.append("auth: OIDC against the customer IdP, RBAC on")
    if "OBS-TELEMETRY" in failed:
        v["otel"] = {"enabled": True, "endpoint": infra.get("otel_collector") or "http://otel-collector:4317", "prometheusScrape": True}
        applied.append("otel: export to the collector")
    if "AGT-CKPT" in failed and (infra.get("db") or {}).get("engine") == "postgres":
        v["checkpointer"] = {"type": "postgres", "dsnSecretRef": f"{c['id']}-pg"}
        applied.append("checkpointer: postgres")
    gates = [{"check": cid, **GATES[cid]} for cid in sorted(failed) if cid in GATES]
    if gates:
        v.setdefault("ci", {})["evalGates"] = gates
        applied.append(f"ci.evalGates: {len(gates)} gate(s)")
    return v, applied


FIXES = {
    "INF-ZONES": ("The cluster's node pool is not spread over three zones, so a zone spread rule can never be met.", TERRAFORM_ZONES),
    "AGT-CKPT": ("Thread state needs a Postgres database to live in, and none is reachable from the cluster.", "Provision a Postgres instance (or reuse the app database) and expose its DSN as a secret."),
    "SEC-SSO-RBAC": ("SSO needs the customer's OIDC issuer URL, which was not provided.", "Ask the customer's identity team for the issuer URL and a client registration."),
    "SEC-SECRETS": ("A secret is written in plain text in the values file.", "Create the Kubernetes secret, reference it, revoke and reissue the exposed key."),
}


def validate(c: dict[str, Any], values: dict[str, Any]) -> dict[str, Any]:
    rep = assess(values, c["infra"], c["agent"], c["traces"])
    gated = {g.get("check") for g in (values.get("ci") or {}).get("evalGates") or []}
    blockers, pending = [], []
    for f in rep["failed"]:
        if f["scope"] == "artifact":
            cause, fix = FIXES.get(f["id"], (f["detail"], ACTIONS[f["id"]][0]))
            blockers.append({"code": f["id"], "title": f["title"], "detail": f["detail"], "evidence": f["evidence"],
                             "cause": cause, "fix": fix})
        elif f["scope"] == "infra":
            pending.append({"check": f["id"], "title": f["title"], "why": f["detail"], "how": ACTIONS[f["id"]][0]})
        elif f["id"] not in gated:
            blockers.append({"code": f["id"], "title": f["title"], "detail": f["detail"], "evidence": f["evidence"],
                             "cause": "A known failure has no release gate in the artefact.", "fix": ACTIONS[f["id"]][2]})
        else:
            pending.append({"check": f["id"], "title": f["title"], "why": f["detail"], "how": ACTIONS[f["id"]][0]})
    return {
        "ready": not blockers, "score": rep["score"], "domains": rep["domains"],
        "blockers": blockers, "pending": pending, "checks_run": len(rep["checks"]),
    }


def generate(c: dict[str, Any]) -> dict[str, Any]:
    values, applied = remediate(c)
    text = yaml.safe_dump(values, sort_keys=False)
    result = validate(c, yaml.safe_load(text))
    return {
        "applied": applied, "validation": result, "draft_yaml": text,
        "yaml": text if result["ready"] else None,
        "status": "ready" if result["ready"] else "blocked",
        "score_before": assess(c["values"], c["infra"], c["agent"], c["traces"])["score"],
        "score_after": result["score"],
        "rotate": literal_secrets(c["values"]),
    }
