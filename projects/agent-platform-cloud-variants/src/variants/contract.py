"""The portability contract: what every cloud variant of the agent platform must provide.

Checks run on the parsed Terraform and Kubernetes files, so editing a file changes the verdict.
"""

import os
from collections.abc import Callable
from pathlib import Path

import hcl2
import yaml

ROOT = Path(os.environ.get("PLATFORM_ROOT", Path(__file__).resolve().parents[2]))
CLOUDS = {"oci": "Oracle Cloud (OKE)", "azure": "Azure (AKS)", "aws": "AWS (EKS)", "gcp": "Google Cloud (GKE)"}
VARIABLES = ("name", "region", "kubernetes_version", "node_min", "node_max", "network_cidr", "agent_namespace", "agent_service_account")
OUTPUTS = ("cluster_name", "cluster_id", "agent_identity", "secret_store_id", "log_destination")


def load_files(cloud: str) -> dict[str, str]:
    paths = [*sorted((ROOT / "terraform" / cloud).glob("*.tf")), *sorted((ROOT / "k8s" / "base").glob("*.yaml")), *sorted((ROOT / "k8s" / "overlays" / cloud).glob("*.yaml"))]
    return {str(p.relative_to(ROOT)): p.read_text() for p in paths}


class Stack:
    def __init__(self, files: dict[str, str]):
        self.resources: dict[str, list[dict]] = {}
        self.variables: set[str] = set()
        self.outputs: set[str] = set()
        self.manifests: list[dict] = []
        for path, text in files.items():
            if path.endswith(".tf"):
                doc = hcl2.loads(text)
                for block in doc.get("resource", []):
                    for kind, named in block.items():
                        self.resources.setdefault(kind, []).extend(named.values())
                self.variables |= {k for block in doc.get("variable", []) for k in block}
                self.outputs |= {k for block in doc.get("output", []) for k in block}
            else:
                self.manifests += [d for d in yaml.safe_load_all(text) if d]

    def has(self, kind: str, path: str = "", want: Callable = lambda v: v is not None) -> bool:
        """True when some resource of this type has a value at the dotted path that satisfies want."""
        for res in self.resources.get(kind, []):
            values = [res]
            for key in filter(None, path.split(".")):
                values = [x for v in values for x in (v.get(key) if isinstance(v.get(key), list) else [v.get(key)]) if isinstance(v, dict)]
            if not path or any(x is not None and want(x) for x in values):
                return True
        return False

    def kind(self, kind: str) -> list[dict]:
        return [m for m in self.manifests if m.get("kind") == kind]


def true(v) -> bool:
    return v is True


def false(v) -> bool:
    return v is False


def contains(text: str) -> Callable:
    return lambda v: text in str(v)


CAPABILITIES: dict[str, tuple[str, dict[str, Callable[[Stack], bool]]]] = {
    "private_api": (
        "Cluster API is private",
        {
            "oci": lambda s: s.has("oci_containerengine_cluster", "endpoint_config.is_public_ip_enabled", false),
            "azure": lambda s: s.has("azurerm_kubernetes_cluster", "private_cluster_enabled", true),
            "aws": lambda s: s.has("aws_eks_cluster", "vpc_config.endpoint_public_access", false),
            "gcp": lambda s: s.has("google_container_cluster", "private_cluster_config.enable_private_endpoint", true),
        },
    ),
    "private_nodes": (
        "Nodes have no public address",
        {
            "oci": lambda s: all(r.get("prohibit_public_ip_on_vnic") is True for r in s.resources.get("oci_core_subnet", [{}])),
            "azure": lambda s: s.has("azurerm_kubernetes_cluster", "default_node_pool.node_public_ip_enabled", false),
            "aws": lambda s: s.has("aws_subnet", "map_public_ip_on_launch", false),
            "gcp": lambda s: s.has("google_container_cluster", "private_cluster_config.enable_private_nodes", true),
        },
    ),
    "workload_identity": (
        "Agent pods get cloud identity, no static keys",
        {
            "oci": lambda s: s.has("oci_containerengine_cluster", "type", contains("ENHANCED")) and s.has("oci_identity_policy", "statements", contains("principal.type='workload'")),
            "azure": lambda s: s.has("azurerm_kubernetes_cluster", "workload_identity_enabled", true) and s.has("azurerm_federated_identity_credential"),
            "aws": lambda s: s.has("aws_eks_pod_identity_association"),
            "gcp": lambda s: s.has("google_container_cluster", "workload_identity_config") and s.has("google_service_account_iam_member", "role", contains("workloadIdentityUser")),
        },
    ),
    "secret_store": (
        "Secrets live in the cloud's vault",
        {
            "oci": lambda s: s.has("oci_kms_vault") and s.has("oci_kms_key"),
            "azure": lambda s: s.has("azurerm_key_vault", "public_network_access_enabled", false) and s.has("azurerm_private_endpoint"),
            "aws": lambda s: s.has("aws_secretsmanager_secret"),
            "gcp": lambda s: s.has("google_secret_manager_secret"),
        },
    ),
    "autoscaling": (
        "Nodes scale between the agreed bounds",
        {
            "oci": lambda s: s.has("oci_containerengine_addon", "addon_name", contains("ClusterAutoscaler")),
            "azure": lambda s: s.has("azurerm_kubernetes_cluster", "default_node_pool.auto_scaling_enabled", true),
            "aws": lambda s: s.has("aws_eks_node_group", "scaling_config.max_size", contains("node_max")),
            "gcp": lambda s: s.has("google_container_node_pool", "autoscaling.max_node_count", contains("node_max")),
        },
    ),
    "audit_logs": (
        "Control plane logs are collected",
        {
            "oci": lambda s: s.has("oci_logging_log", "configuration.source.resource", contains("oci_containerengine_cluster")),
            "azure": lambda s: s.has("azurerm_kubernetes_cluster", "oms_agent.log_analytics_workspace_id"),
            "aws": lambda s: s.has("aws_eks_cluster", "enabled_cluster_log_types", contains("audit")),
            "gcp": lambda s: s.has("google_container_cluster", "logging_config.enable_components", contains("APISERVER")),
        },
    ),
    "network_policy": (
        "NetworkPolicy is actually enforced",
        {
            "oci": lambda s: any(h["metadata"]["name"] == "calico" for h in s.kind("HelmRelease")),
            "azure": lambda s: s.has("azurerm_kubernetes_cluster", "network_profile.network_policy"),
            "aws": lambda s: s.has("aws_eks_addon", "configuration_values", contains("enableNetworkPolicy")),
            "gcp": lambda s: s.has("google_container_cluster", "datapath_provider", contains("ADVANCED_DATAPATH")),
        },
    ),
}


def _containers(s: Stack) -> list[dict]:
    return [c for d in s.kind("Deployment") for c in d["spec"]["template"]["spec"]["containers"]]


WORKLOAD: dict[str, tuple[str, Callable[[Stack], bool]]] = {
    "pinned_image": ("Agent image is pinned by digest", lambda s: bool(_containers(s)) and all("@sha256:" in c["image"] for c in _containers(s))),
    "non_root": ("Agent runs as non-root", lambda s: all(d["spec"]["template"]["spec"].get("securityContext", {}).get("runAsNonRoot") is True for d in s.kind("Deployment"))),
    "limits": ("Agent has CPU and memory limits", lambda s: all({"cpu", "memory"} <= set(c.get("resources", {}).get("limits", {})) for c in _containers(s))),
    "disruption": ("Upgrades keep workers running", lambda s: any(p["spec"].get("minAvailable", 0) >= 1 for p in s.kind("PodDisruptionBudget"))),
    "egress": ("Egress is limited by default", lambda s: any("Egress" in n["spec"].get("policyTypes", []) and n["spec"].get("podSelector") == {} for n in s.kind("NetworkPolicy"))),
}


def check(cloud: str, files: dict[str, str] | None = None) -> dict:
    stack = Stack(files if files is not None else load_files(cloud))
    rows = [{"id": key, "title": title, "ok": bool(test[cloud](stack))} for key, (title, test) in CAPABILITIES.items()]
    rows += [{"id": key, "title": title, "ok": bool(test(stack))} for key, (title, test) in WORKLOAD.items()]
    missing = [f"variable {v}" for v in VARIABLES if v not in stack.variables] + [f"output {o}" for o in OUTPUTS if o not in stack.outputs]
    rows.append({"id": "interface", "title": "Same inputs and outputs as every other cloud", "ok": not missing, "detail": ", ".join(missing)})
    return {"cloud": cloud, "label": CLOUDS[cloud], "passed": all(r["ok"] for r in rows), "checks": rows}


def matrix() -> list[dict]:
    return [check(c) for c in CLOUDS]
