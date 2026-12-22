"""Plausible bad pull requests against the platform files, and the gate that judges them."""

import difflib

from variants.contract import check, load_files

CHANGES = {
    "oci-public-api": ("oci", "Give the OKE API a public address to debug from a laptop", "terraform/oci/main.tf", "is_public_ip_enabled = false", "is_public_ip_enabled = true"),
    "oci-drop-calico": ("oci", "Remove Calico from the Oracle overlay to speed up installs", "k8s/overlays/oci/kustomization.yaml", None, None),
    "azure-public-vault": ("azure", "Open Key Vault to the internet for a vendor integration", "terraform/azure/main.tf", "public_network_access_enabled = false", "public_network_access_enabled = true"),
    "azure-fixed-nodes": ("azure", "Turn off node autoscaling to make costs predictable", "terraform/azure/main.tf", "auto_scaling_enabled   = true", "auto_scaling_enabled   = false"),
    "aws-public-api": ("aws", "Re-enable the public EKS endpoint", "terraform/aws/main.tf", "endpoint_public_access  = false", "endpoint_public_access  = true"),
    "all-image-tag": ("oci", "Deploy the agent image by the :latest tag", "k8s/base/agent-worker.yaml", "agent-worker@sha256:9f2b6c0e4a1d8f3b7c5e2a9d4f6b1c8e0a3d5f7b9c2e4a6d8f0b1c3e5a7d9f2b", "agent-worker:latest"),
    "oci-node-size": ("oci", "Give agent nodes more memory", "terraform/oci/main.tf", "memory_in_gbs = 16", "memory_in_gbs = 32"),
}


def apply(change_id: str) -> tuple[str, str, dict[str, str], dict[str, str]]:
    cloud, _title, path, old, new = CHANGES[change_id]
    before = load_files(cloud)
    after = dict(before)
    if change_id == "oci-drop-calico":
        path = "k8s/overlays/oci/calico.yaml"
        del after[path]
    else:
        if old not in after[path]:
            raise ValueError(f"{change_id}: the text to change is no longer in {path}")
        after[path] = after[path].replace(old, new, 1)
    return cloud, path, before, after


def review(change_id: str) -> dict:
    cloud, path, before, after = apply(change_id)
    diff = "".join(difflib.unified_diff(before[path].splitlines(True), after.get(path, "").splitlines(True), f"a/{path}", f"b/{path}", n=2))
    result = check(cloud, after)
    failed = [r for r in result["checks"] if not r["ok"]]
    return {"change": change_id, "title": CHANGES[change_id][1], "cloud": result["label"], "diff": diff, "allowed": not failed, "failed": failed}
