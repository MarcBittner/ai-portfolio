"""Customer cluster profiles the chart is rendered against. All are invented but follow each platform's documented defaults."""

from __future__ import annotations

PROFILES: list[dict] = [
    {"id": "aks", "name": "Azure AKS", "kube": "1.30", "arch": "amd64", "ingress": ["nginx"], "cert_manager": True,
     "storage": {"default": ["ReadWriteOnce"], "azurefile": ["ReadWriteOnce", "ReadWriteMany"]},
     "security": "baseline", "mirror": None, "needs_requests": False, "node_memory_gi": 12.0,
     "note": "Managed Azure cluster, two 16 GB nodes"},
    {"id": "eks", "name": "AWS EKS", "kube": "1.29", "arch": "amd64", "ingress": ["alb"], "cert_manager": False,
     "storage": {"gp3": ["ReadWriteOnce"], "efs": ["ReadWriteOnce", "ReadWriteMany"]},
     "security": "baseline", "mirror": None, "needs_requests": False, "node_memory_gi": 12.0,
     "note": "Load balancer controller, no cert-manager, EBS and EFS storage"},
    {"id": "autopilot", "name": "GKE Autopilot", "kube": "1.30", "arch": "amd64", "ingress": ["nginx"], "cert_manager": True,
     "storage": {"default": ["ReadWriteOnce"], "filestore": ["ReadWriteOnce", "ReadWriteMany"]},
     "security": "baseline", "mirror": None, "needs_requests": True, "node_memory_gi": 12.0,
     "note": "Every container must declare resource requests; no host mounts"},
    {"id": "openshift", "name": "OpenShift", "kube": "1.28", "arch": "amd64", "ingress": ["openshift-default"], "cert_manager": True,
     "storage": {"ocs-rbd": ["ReadWriteOnce"], "ocs-cephfs": ["ReadWriteOnce", "ReadWriteMany"]},
     "security": "openshift", "mirror": None, "needs_requests": False, "node_memory_gi": 24.0,
     "note": "Assigns each project its own user id range and rejects fixed ids"},
    {"id": "airgap", "name": "Air-gapped, restricted", "kube": "1.27", "arch": "amd64", "ingress": ["nginx"], "cert_manager": False,
     "storage": {"default": ["ReadWriteOnce"], "nfs": ["ReadWriteOnce", "ReadWriteMany"]},
     "security": "restricted", "mirror": "registry.corp.internal", "needs_requests": False, "node_memory_gi": 12.0,
     "note": "No internet; restricted Pod Security Standard enforced"},
    {"id": "k3s", "name": "k3s on one ARM box", "kube": "1.30", "arch": "arm64", "ingress": ["traefik"], "cert_manager": False,
     "storage": {"local-path": ["ReadWriteOnce"]},
     "security": "baseline", "mirror": None, "needs_requests": False, "node_memory_gi": 3.5,
     "note": "Home-lab style install, 4 GB of memory"},
]

BY_ID = {p["id"]: p for p in PROFILES}
