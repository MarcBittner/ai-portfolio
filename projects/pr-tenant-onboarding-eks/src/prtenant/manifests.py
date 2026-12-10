"""Everything the merged pull request would hand to Terraform and Argo CD. Illustrative: never applied."""

from __future__ import annotations

import yaml


def _docs(*objects: dict) -> str:
    return "---\n".join(yaml.safe_dump(o, sort_keys=False) for o in objects)


def _obj(api: str, kind: str, name: str, namespace: str = "", **body: object) -> dict:
    meta = {"name": name, **({"namespace": namespace} if namespace else {})}
    return {"apiVersion": api, "kind": kind, "metadata": meta, **body}


def render(t: dict) -> dict[str, str]:
    n = t["name"]
    namespace = _obj("v1", "Namespace", n)
    namespace["metadata"]["labels"] = {"istio-injection": "enabled", "pod-security.kubernetes.io/enforce": "restricted"}
    account = _obj("v1", "ServiceAccount", "app", n)
    account["metadata"]["annotations"] = {"eks.amazonaws.com/role-arn": f"arn:aws:iam::111122223333:role/tenant-{n}"}
    quota = _obj("v1", "ResourceQuota", "tenant", n,
                 spec={"hard": {"requests.cpu": str(t["cpu"]), "requests.memory": f"{t['memory_gib']}Gi"}})
    binding = _obj("rbac.authorization.k8s.io/v1", "RoleBinding", "owners", n,
                   roleRef={"apiGroup": "rbac.authorization.k8s.io", "kind": "ClusterRole", "name": "edit"},
                   subjects=[{"kind": "Group", "name": t["owner"]}])
    sources = [{}] if "*" in t["allow_from"] else [
        {"namespaceSelector": {"matchLabels": {"kubernetes.io/metadata.name": s}}} for s in t["allow_from"]]
    network = _obj("networking.k8s.io/v1", "NetworkPolicy", "ingress", n,
                   spec={"podSelector": {}, "policyTypes": ["Ingress"], "ingress": [{"from": sources}]})
    peer = _obj("security.istio.io/v1", "PeerAuthentication", "default", n, spec={"mtls": {"mode": t["mtls"]}})
    who = {} if "*" in t["allow_from"] else {"from": [{"source": {"namespaces": t["allow_from"]}}]}
    authz = _obj("security.istio.io/v1", "AuthorizationPolicy", "tenant-only", n, spec={"action": "ALLOW", "rules": [who]})
    secret = _obj("external-secrets.io/v1", "ExternalSecret", "app", n, spec={
        "secretStoreRef": {"kind": "ClusterSecretStore", "name": "aws-secrets-manager"}, "target": {"name": "app"},
        "dataFrom": [{"find": {"path": t["secrets_path"]}}]})
    argo = _obj("argoproj.io/v1alpha1", "Application", f"tenant-{n}", "argocd", spec={
        "project": "tenants", "destination": {"server": "https://kubernetes.default.svc", "namespace": n},
        "source": {"repoURL": "https://github.com/example-org/platform-tenants", "targetRevision": "main",
                   "path": f"tenants/{n}"},
        "syncPolicy": {"automated": {"prune": True, "selfHeal": True}}})
    actions = ", ".join(f'"{a}"' for a in t["iam_actions"])
    terraform = f'''module "tenant_role" {{
  source          = "../../modules/irsa-role"
  name            = "tenant-{n}"
  namespace       = "{n}"
  service_account = "app"
  actions         = [{actions}]
  resources       = ["arn:aws:s3:::tenant-data/{n}/*"]
}}
'''
    return {"namespace.yaml": _docs(namespace, quota, binding, account), "network.yaml": _docs(network, peer, authz),
            "secrets.yaml": _docs(secret), "iam.tf": terraform, "argocd-app.yaml": _docs(argo)}
