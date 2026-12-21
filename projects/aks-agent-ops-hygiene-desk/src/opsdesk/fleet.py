"""Synthetic but fixed cluster state: workloads, 14 days of metrics, CVEs, secrets, maintenance items."""
from __future__ import annotations

import math
import random

DAYS = 14

WORKLOADS = [
    {"id": "intake-agent", "kind": "agent", "replicas": 3, "pdb": True, "probes": True, "rollback_rev": True, "slo": 99.9, "p95_ms": 1800, "restarts_7d": 1, "mem_pct": 62},
    {"id": "summarizer-agent", "kind": "agent", "replicas": 2, "pdb": True, "probes": True, "rollback_rev": True, "slo": 99.5, "p95_ms": 4200, "restarts_7d": 9, "mem_pct": 91},
    {"id": "scheduler-agent", "kind": "agent", "replicas": 1, "pdb": False, "probes": False, "rollback_rev": False, "slo": 99.5, "p95_ms": 900, "restarts_7d": 0, "mem_pct": 48},
    {"id": "gateway-api", "kind": "service", "replicas": 3, "pdb": True, "probes": True, "rollback_rev": True, "slo": 99.95, "p95_ms": 300, "restarts_7d": 0, "mem_pct": 55},
    {"id": "queue-worker", "kind": "service", "replicas": 2, "pdb": True, "probes": True, "rollback_rev": True, "slo": 99.5, "p95_ms": 700, "restarts_7d": 2, "mem_pct": 70},
]

PIPELINE = [
    {"id": "intake-agent", "last_deploys": ["ok", "ok", "ok", "ok"], "mean_min": 6},
    {"id": "summarizer-agent", "last_deploys": ["ok", "rolled_back", "ok", "failed"], "mean_min": 11},
    {"id": "scheduler-agent", "last_deploys": ["ok", "ok", "ok", "ok"], "mean_min": 5},
    {"id": "gateway-api", "last_deploys": ["ok", "ok", "ok", "ok"], "mean_min": 7},
    {"id": "queue-worker", "last_deploys": ["ok", "failed", "ok", "ok"], "mean_min": 8},
]

CVES = [
    {"id": "CVE-2026-1101", "severity": "critical", "component": "base image python:3.11-slim (openssl)", "workload": "intake-agent", "age_days": 3, "fix": "rebuild on patched base image"},
    {"id": "CVE-2026-0870", "severity": "high", "component": "containerd node runtime", "workload": "all nodes", "age_days": 22, "fix": "AKS node image upgrade"},
    {"id": "CVE-2026-0455", "severity": "high", "component": "pydantic-core 2.14", "workload": "summarizer-agent", "age_days": 41, "fix": "bump to 2.20 and run eval suite"},
    {"id": "CVE-2026-0312", "severity": "medium", "component": "nginx-ingress 1.9", "workload": "gateway-api", "age_days": 60, "fix": "helm upgrade ingress chart"},
    {"id": "CVE-2025-9920", "severity": "medium", "component": "requests 2.28", "workload": "queue-worker", "age_days": 95, "fix": "bump to 2.32"},
    {"id": "CVE-2026-1190", "severity": "low", "component": "busybox in debug sidecar", "workload": "scheduler-agent", "age_days": 12, "fix": "drop the debug sidecar"},
]
SLA_DAYS = {"critical": 7, "high": 30, "medium": 90, "low": 180}

SECRETS = [
    {"id": "llm-provider-key", "store": "Key Vault", "owner": "agent platform", "age_days": 44, "max_days": 90, "consumers": ["intake-agent", "summarizer-agent"], "rotation": "dual-key overlap, no restart"},
    {"id": "db-connection", "store": "Key Vault", "owner": "data", "age_days": 78, "max_days": 90, "consumers": ["gateway-api", "queue-worker"], "rotation": "managed identity, rotate password then restart"},
    {"id": "storage-sas", "store": "Key Vault", "owner": "platform", "age_days": 101, "max_days": 90, "consumers": ["summarizer-agent"], "rotation": "regenerate SAS, roll deployment"},
    {"id": "ci-service-principal", "store": "Key Vault", "owner": "platform", "age_days": 160, "max_days": 180, "consumers": ["deploy pipeline"], "rotation": "new client secret, update federated credential"},
]

MAINTENANCE = [
    {"id": "aks-k8s-minor", "what": "AKS Kubernetes 1.29 to 1.30", "due_in_days": 38, "window_hours": 4, "why": "1.29 leaves standard support"},
    {"id": "node-image", "what": "Weekly node image upgrade", "due_in_days": 4, "window_hours": 2, "why": "carries the containerd fix"},
    {"id": "cert-ingress", "what": "Ingress TLS certificate renewal", "due_in_days": 19, "window_hours": 1, "why": "certificate expires"},
    {"id": "dep-sweep", "what": "Monthly dependency sweep", "due_in_days": 11, "window_hours": 3, "why": "3 packages two minors behind"},
]

DEPS = [
    {"name": "fastapi", "pinned": "0.109", "latest": "0.115", "behind_minors": 6},
    {"name": "pydantic-core", "pinned": "2.14", "latest": "2.27", "behind_minors": 13},
    {"name": "httpx", "pinned": "0.26", "latest": "0.28", "behind_minors": 2},
    {"name": "uvicorn", "pinned": "0.30", "latest": "0.32", "behind_minors": 2},
]


def series(wid: str) -> dict[str, list[float]]:
    """14 daily points per workload: error %, p95 ms, tokens per day (thousands)."""
    r = random.Random(wid)
    w = next(x for x in WORKLOADS if x["id"] == wid)
    err, lat, tok = [], [], []
    base_err = {"summarizer-agent": 0.06, "queue-worker": 0.03}.get(wid, 0.015)
    growth = {"summarizer-agent": 0.045, "intake-agent": 0.025}.get(wid, 0.008)
    for d in range(DAYS):
        ramp = (d / DAYS) ** 2 * (2.4 if wid == "summarizer-agent" else 0.0)
        err.append(round(max(0.0, base_err + ramp + r.uniform(-0.01, 0.012)), 4))
        lat.append(round(w["p95_ms"] * (1 + 0.15 * d / DAYS * (1 if wid == "summarizer-agent" else 0)) * r.uniform(0.94, 1.06)))
        tok.append(round(900 * math.exp(growth * d) * r.uniform(0.95, 1.05), 1))
    return {"error_pct": err, "p95_ms": lat, "tokens_k": tok}
