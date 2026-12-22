"""Turns one customer's choices into the files a GitOps pipeline needs: tfvars and a Flux Kustomization."""

import ipaddress
import re

from variants.contract import CLOUDS

REGIONS = {"oci": ["us-ashburn-1", "eu-frankfurt-1"], "azure": ["eastus2", "westeurope"], "aws": ["us-east-1", "eu-central-1"], "gcp": ["us-central1", "europe-west3"]}
SIZES = {"small": (2, 4), "medium": (3, 10), "large": (5, 30)}
EXTRA = {
    "oci": ["compartment_id", "availability_domain", "node_image_id"],
    "azure": [],
    "aws": [],
    "gcp": ["project_id"],
}


def onboard(customer: str, cloud: str, region: str, size: str, network_cidr: str) -> dict:
    if not re.fullmatch(r"[a-z][a-z0-9-]{2,17}", customer):
        raise ValueError("customer: 3 to 18 characters, lower case letters, digits and hyphens (cloud resource name limits)")
    if cloud not in CLOUDS or region not in REGIONS[cloud]:
        raise ValueError(f"region must be one of {REGIONS.get(cloud, [])}")
    if size not in SIZES:
        raise ValueError(f"size must be one of {list(SIZES)}")
    net = ipaddress.ip_network(network_cidr)
    if net.version != 4 or not net.is_private or net.prefixlen > 16:
        raise ValueError("network: a private IPv4 range of /16 or larger")
    if net.overlaps(ipaddress.ip_network("10.0.0.0/16")) or net.overlaps(ipaddress.ip_network("10.244.0.0/16")):
        raise ValueError("network: overlaps the cluster service or pod range (10.0.0.0/16, 10.244.0.0/16)")
    low, high = SIZES[size]
    tfvars = {"name": customer, "region": region, "kubernetes_version": "1.31", "node_min": low, "node_max": high, "network_cidr": str(net)}
    lines = [f'{k} = "{v}"' if isinstance(v, str) else f"{k} = {v}" for k, v in tfvars.items()]
    lines += [f'# {k} is read from the customer tenancy by the pipeline: TF_VAR_{k}' for k in EXTRA[cloud]]
    flux = (
        "apiVersion: kustomize.toolkit.fluxcd.io/v1\nkind: Kustomization\nmetadata:\n"
        f"  name: agents-{customer}\n  namespace: flux-system\nspec:\n  interval: 5m\n  path: ./k8s/overlays/{cloud}\n  prune: true\n  wait: true\n"
        "  sourceRef: {kind: GitRepository, name: platform}\n"
        "  postBuild:\n    substituteFrom:\n      - {kind: ConfigMap, name: terraform-outputs}\n"
    )
    pipeline = [f"terraform -chdir=terraform/{cloud} init", f"terraform -chdir=terraform/{cloud} plan -var-file={customer}.tfvars -out=plan", "portability gate on the change", "terraform apply plan", "flux reconciles the overlay"]
    return {"files": {f"{customer}.tfvars": "\n".join(lines) + "\n", f"clusters/{customer}/agents.yaml": flux}, "pipeline": pipeline}
