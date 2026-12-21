from __future__ import annotations

import yaml

from drainplan.fleet import Workload


def deployment(w: Workload) -> str:
    spot = w.spot_ok
    spec = {
        "apiVersion": "apps/v1", "kind": "Deployment",
        "metadata": {"name": w.id, "labels": {"app": w.id}},
        "spec": {
            "replicas": w.replicas,
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "selector": {"matchLabels": {"app": w.id}},
            "template": {
                "metadata": {"labels": {"app": w.id}},
                "spec": {
                    "terminationGracePeriodSeconds": 120 if spot else 30,
                    "tolerations": [{"key": "capacity", "operator": "Equal", "value": "spot", "effect": "NoSchedule"}] if spot else [],
                    "affinity": {"nodeAffinity": {"requiredDuringSchedulingIgnoredDuringExecution": {"nodeSelectorTerms": [{
                        "matchExpressions": [
                            {"key": "topology.kubernetes.io/region", "operator": "In", "values": list(w.regions)},
                            {"key": "gpu.vram-gb", "operator": "Gt", "values": [str(w.min_vram - 1)]},
                            *([] if spot else [{"key": "capacity", "operator": "NotIn", "values": ["spot"]}]),
                        ]}]}}},
                    "containers": [{"name": "server", "image": f"registry.internal/inference/{w.id}:stable",
                                    "resources": {"limits": {"nvidia.com/gpu": w.gpus_per_replica}},
                                    "readinessProbe": {"httpGet": {"path": "/ready", "port": 8000}, "periodSeconds": 5}}],
                },
            },
        },
    }
    return yaml.safe_dump(spec, sort_keys=False)

