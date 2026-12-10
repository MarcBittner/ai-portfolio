"""An in-memory model of the shared platform: what each tenant gets from one pipeline run."""

from __future__ import annotations

from .spec import EXISTING, TenantSpec


def tenant(name: str, baseline: str = "high", vcpu: int = 32, memory_gib: int = 128, group: str = "") -> dict:
    project = f"tn-{name}"
    sa = f"{name}-app@{project}.iam"
    return {
        "name": name, "project": project, "baseline": baseline,
        "folder": f"assured-workloads/fedramp-{baseline}",
        "service_account": sa,
        "bindings": [
            {"member": sa, "role": "roles/storage.objectUser", "scope": project},
            {"member": f"group:{group or name + '-owners@example.gov'}", "role": "roles/viewer", "scope": project},
        ],
        "workload_identity": f"{name}/app",
        "kms_key": f"{project}/keyRings/tenant/cryptoKeys/cmek",
        "data_key": f"{project}/keyRings/tenant/cryptoKeys/cmek",
        "perimeter": f"sp_{name.replace('-', '_')}",
        "network_policy": {"default_deny": True, "allow_from": [name]},
        "pod_security": "restricted",
        "binary_authorization": "ENFORCED",
        "quota": {"vcpu": vcpu, "memory_gib": memory_gib},
        "log_view": f'resource.labels.project_id="{project}"',
    }


def build(spec: TenantSpec) -> dict:
    tenants = {n: tenant(n) for n in EXISTING}
    tenants[spec.name] = tenant(spec.name, spec.baseline, spec.vcpu, spec.memory_gib, spec.group)
    return tenants


def _shared_key(t: dict, other: dict) -> None:
    t["data_key"] = other["kms_key"]
    other["bindings"].append({"member": t["service_account"], "role": "roles/cloudkms.cryptoKeyDecrypter",
                              "scope": other["project"]})


def _broad_role(t: dict, other: dict) -> None:
    t["bindings"].append({"member": t["service_account"], "role": "roles/viewer", "scope": "folder"})


def _open_network(t: dict, other: dict) -> None:
    other["network_policy"] = {"default_deny": False, "allow_from": ["*"]}


def _unsigned_images(t: dict, other: dict) -> None:
    t["binary_authorization"] = "DRYRUN"


def _wide_log_view(t: dict, other: dict) -> None:
    t["log_view"] = 'resource.type="k8s_container"'


FAULTS = {
    "shared-key": ("Reuse another tenant's encryption key", _shared_key),
    "broad-role": ("Grant the app a folder-wide viewer role", _broad_role),
    "open-network": ("Delete a neighbour's default-deny network policy", _open_network),
    "unsigned-images": ("Put Binary Authorization in dry-run", _unsigned_images),
    "wide-log-view": ("Widen the tenant's log view filter", _wide_log_view),
}


def inject(tenants: dict, name: str, fault: str) -> dict:
    other = next(n for n in tenants if n != name)
    FAULTS[fault][1](tenants[name], tenants[other])
    return tenants
