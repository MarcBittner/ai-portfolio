"""Tenant isolation manifests from an approved quota. Namespace + ResourceQuota + default-deny NetworkPolicy."""

from __future__ import annotations

import yaml


def tenant_manifests(tenant: str, q: dict, decision: str) -> str:
    if q["gpus"] == 0:
        return ""
    labels = {"platform/tenant": tenant, "platform/tier": q["tier"], "platform/review": decision}
    docs = [
        {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": f"t-{tenant}", "labels": labels}},
        {"apiVersion": "v1", "kind": "ResourceQuota", "metadata": {"name": "gpu-quota", "namespace": f"t-{tenant}"},
         "spec": {"hard": {"requests.nvidia.com/gpu": str(q["gpus"]), "requests.amd.com/gpu": str(q["gpus"]),
                           "requests.memory": f"{q['gpus'] * 64}Gi", "pods": str(max(4, q["gpus"] * 4))}}},
        {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "default-deny", "namespace": f"t-{tenant}"},
         "spec": {"podSelector": {}, "policyTypes": ["Ingress", "Egress"],
                  "ingress": [{"from": [{"namespaceSelector": {"matchLabels": {"platform/role": "gateway"}}}]}],
                  "egress": [{"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "kube-system"}}}],
                              "ports": [{"protocol": "UDP", "port": 53}]}]}},
    ]
    return yaml.safe_dump_all(docs, sort_keys=False)
