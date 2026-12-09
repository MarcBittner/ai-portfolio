"""GitOps artefacts for one spec: Terraform variables for the module in deploy/terraform, Helm values for deploy/chart, Argo CD Application."""

from __future__ import annotations

import hashlib
import json

import yaml

from .spec import Spec

NODE_TYPES = {
    "aws": {32: "r6i.xlarge", 64: "r6i.2xlarge", 128: "r6i.4xlarge", 256: "r6i.8xlarge"},
    "gcp": {32: "n2-highmem-4", 64: "n2-highmem-8", 128: "n2-highmem-16", 256: "n2-highmem-32"},
    "azure": {32: "Standard_E4s_v5", 64: "Standard_E8s_v5", 128: "Standard_E16s_v5", 256: "Standard_E32s_v5"},
}
ZONES = {"aws": ("a", "b", "c"), "gcp": ("-a", "-b", "-c"), "azure": ("-1", "-2", "-3")}


def node_type(s: Spec) -> str:
    return next(t for size, t in sorted(NODE_TYPES[s.cloud].items()) if size >= s.memory_gb)


def tfvars(s: Spec) -> str:
    v = {
        "cluster_name": s.name, "region": s.region, "instance_type": node_type(s), "node_count": s.shards * s.replicas,
        "zones": [s.region + z for z in ZONES[s.cloud]][: max(1, min(s.replicas, 3))],
        "disk_gb": s.disk_gb, "team": s.team, "environment": s.env,
    }
    return "".join(f"{k} = {json.dumps(val)}\n" for k, val in v.items())


def helm_values(s: Spec, version: str, bad_memory_limit: bool = False) -> str:
    # headroom left for the kubelet and page cache; a limit below the server's own cache settings is what gets pods OOM-killed
    limit = 6 if bad_memory_limit else int(s.memory_gb * 0.85)
    doc = {
        "image": {"repository": "registry.internal.example/columnar-db", "tag": version},
        "shards": s.shards, "replicasPerShard": s.replicas,
        "resources": {"memoryRequestGi": int(s.memory_gb * 0.75), "memoryLimitGi": limit},
        "server": {"cacheSizeGi": s.memory_gb // 4, "retentionDays": s.retention_days},
        "storage": {"sizeGi": s.disk_gb},
        "service": {"internalOnly": s.exposure == "private"},
        "podDisruptionBudget": {"maxUnavailable": 1},
    }
    return yaml.safe_dump(doc, sort_keys=False)


def argo_app(s: Spec) -> str:
    doc = {
        "apiVersion": "argoproj.io/v1alpha1", "kind": "Application",
        "metadata": {"name": s.name, "namespace": "argocd", "labels": {"team": s.team, "env": s.env}},
        "spec": {
            "project": "databases",
            "source": {"repoURL": "https://git.internal.example/platform/clusters.git", "path": "deploy/chart", "targetRevision": "main",
                       "helm": {"valueFiles": [f"../clusters/{s.cloud}/{s.region}/{s.name}.yaml"]}},
            "destination": {"server": f"https://{s.cloud}-{s.region}.k8s.internal.example", "namespace": f"db-{s.team}"},
            "syncPolicy": {"syncOptions": ["CreateNamespace=true"]} if s.env == "prod"
            else {"automated": {"prune": False, "selfHeal": True}, "syncOptions": ["CreateNamespace=true"]},
        },
    }
    return yaml.safe_dump(doc, sort_keys=False)


def artefacts(s: Spec, version: str = "24.8", bad_memory_limit: bool = False) -> dict:
    files = {
        f"deploy/terraform/{s.cloud}/{s.name}.tfvars": tfvars(s),
        f"deploy/clusters/{s.cloud}/{s.region}/{s.name}.yaml": helm_values(s, version, bad_memory_limit),
        f"deploy/argocd/{s.name}.yaml": argo_app(s),
    }
    digest = hashlib.sha256("".join(k + v for k, v in sorted(files.items())).encode()).hexdigest()[:12]
    return {"files": files, "plan_id": digest}
