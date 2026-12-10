"""One app definition rendered into the Kubernetes and GitOps files for each environment."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

import yaml

APP = {
    "name": "contract-search",
    "version": "2.4.1",
    "port": 8443,
    "images": ["api", "indexer"],
    "database": {"name": "postgres", "port": 5432},
    "secret": "contract-search-db",
    "outside_hosts": ["api.model-vendor.example", "updates.search-lib.example"],
}


@dataclass(frozen=True)
class Environment:
    id: str
    title: str
    registry: str
    outside_egress: bool
    secret_store: str
    sync: str
    replicas: int
    note: str


ENVIRONMENTS = {
    e.id: e for e in (
        Environment("commercial", "Commercial cloud", "registry.example.com", True, "cloud-secrets-manager", "automated", 2,
                    "Named outside hosts are allowed through an egress gateway. Everything else is denied."),
        Environment("gov-high", "Government cloud, high baseline", "registry.gov.internal", False, "govcloud-secrets-manager", "automated", 3,
                    "No traffic leaves the cluster. Images come from the mirrored registry. The model runs inside."),
        Environment("il5", "Isolated, impact level 5", "zarf-registry.zarf.svc:5000", False, "in-cluster-vault", "manual", 3,
                    "Disconnected: images arrive in a signed package, and a person starts each sync."),
    )
}


def digest(image: str) -> str:
    return "sha256:" + hashlib.sha256(f"{APP['name']}/{image}:{APP['version']}".encode()).hexdigest()


def _dump(*docs: dict) -> str:
    return "---\n".join(yaml.safe_dump(d, sort_keys=False, width=120) for d in docs)


def _meta(name: str, **extra) -> dict:
    return {"name": name, "namespace": APP["name"], **extra}


def _deployment(env: Environment) -> dict:
    containers = [{
        "name": image,
        "image": f"{env.registry}/{APP['name']}/{image}@{digest(image)}",
        "securityContext": {"runAsNonRoot": True, "readOnlyRootFilesystem": True, "allowPrivilegeEscalation": False,
                            "capabilities": {"drop": ["ALL"]}},
        "env": [{"name": "DATABASE_PASSWORD", "valueFrom": {"secretKeyRef": {"name": APP["secret"], "key": "password"}}}],
        "resources": {"requests": {"cpu": "250m", "memory": "256Mi"}, "limits": {"memory": "512Mi"}},
    } for image in APP["images"]]
    return {"apiVersion": "apps/v1", "kind": "Deployment", "metadata": _meta(APP["name"]), "spec": {
        "replicas": env.replicas, "strategy": {"rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
        "selector": {"matchLabels": {"app": APP["name"]}},
        "template": {"metadata": {"labels": {"app": APP["name"]}},
                     "spec": {"serviceAccountName": APP["name"], "automountServiceAccountToken": False, "containers": containers}}}}


def _network(env: Environment) -> list[dict]:
    selector = {"matchLabels": {"app": APP["name"]}}

    def policy(name: str, spec: dict) -> dict:
        return {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": _meta(name), "spec": spec}

    def to_namespace(ns: str, port: int, protocol: str = "TCP") -> dict:
        return {"to": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": ns}}}],
                "ports": [{"port": port, "protocol": protocol}]}

    egress = [to_namespace("kube-system", 53, "UDP"), to_namespace("data", APP["database"]["port"])]
    if env.outside_egress:
        egress.append(to_namespace("egress-gateway", 443))
    return [
        policy("default-deny", {"podSelector": {}, "policyTypes": ["Ingress", "Egress"]}),
        policy("allow-from-ingress-gateway", {"podSelector": selector, "policyTypes": ["Ingress"], "ingress": [
            {"from": [{"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": "ingress-gateway"}}}],
             "ports": [{"port": APP["port"], "protocol": "TCP"}]}]}),
        policy("allow-needed-egress", {"podSelector": selector, "policyTypes": ["Egress"], "egress": egress}),
    ]


def render(env_id: str) -> dict[str, str]:
    env = ENVIRONMENTS[env_id]
    name = APP["name"]
    namespace = {"apiVersion": "v1", "kind": "Namespace", "metadata": {
        "name": name, "labels": {"pod-security.kubernetes.io/enforce": "restricted"}}}
    account = {"apiVersion": "v1", "kind": "ServiceAccount", "metadata": _meta(name), "automountServiceAccountToken": False}
    role = {"apiVersion": "rbac.authorization.k8s.io/v1", "kind": "Role", "metadata": _meta(name),
            "rules": [{"apiGroups": [""], "resources": ["configmaps"], "resourceNames": [f"{name}-config"], "verbs": ["get"]}]}
    secret = {"apiVersion": "external-secrets.io/v1", "kind": "ExternalSecret", "metadata": _meta(APP["secret"]), "spec": {
        "secretStoreRef": {"kind": "ClusterSecretStore", "name": env.secret_store},
        "data": [{"secretKey": "password", "remoteRef": {"key": f"{env.id}/{name}/db-password"}}]}}
    sync = {"syncOptions": ["CreateNamespace=false"]}
    if env.sync == "automated":
        sync["automated"] = {"prune": True, "selfHeal": True}
    argo = {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application", "metadata": {"name": f"{name}-{env.id}", "namespace": "argocd"},
            "spec": {"source": {"repoURL": "https://git.internal.example/platform/apps.git", "path": f"environments/{env.id}",
                                "targetRevision": f"v{APP['version']}"},
                     "destination": {"server": "https://kubernetes.default.svc", "namespace": name}, "syncPolicy": sync}}
    return {
        "namespace.yaml": _dump(namespace),
        "deployment.yaml": _dump(_deployment(env)),
        "network-policy.yaml": _dump(*_network(env)),
        "access.yaml": _dump(account, role),
        "secrets.yaml": _dump(secret),
        "argocd-application.yaml": _dump(argo),
    }
