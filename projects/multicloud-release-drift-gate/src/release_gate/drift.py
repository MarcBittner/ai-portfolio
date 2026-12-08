"""Read `terraform show -json` plan output and classify what differs from the code."""

import re

# First match wins. (pattern on "<resource type>.<attribute path>", class, severity)
RULES = [
    (r"public_network_access|publicly_accessible|public_access|ipv4_enabled|authorized_networks|"
     r"source_ranges|cidr_blocks|kubernetes_service.*\.type$|ingress", "exposure", "block"),
    (r"encrypt|kms|tls|ssl|privileged|run_as_non_root|allow_privilege_escalation|"
     r"read_only_root|capabilities|pod-security|automount|iam|role_binding|policy",
     "security", "block"),
    (r"backup|retention|point_in_time|deletion_protection|versioning|skip_final_snapshot",
     "data-protection", "block"),
    (r"replicas|min_node|min_capacity|multi_az|availability|resources\.(limits|requests)|"
     r"memory|probe|\.image$", "reliability", "block"),
    (r"instance_type|machine_type|\.tier$|vm_size|sku|max_node|max_capacity|disk_size|node_count",
     "capacity-cost", "review"),
    (r"labels|tags|annotations|description", "metadata", "info"),
]
STATEFUL = re.compile(r"db_instance|sql_database|database|bucket|storage|volume|disk")
RANK = {"block": 0, "review": 1, "info": 2}
MAX_CHANGES = 500


class PlanError(ValueError):
    pass


def flatten(value, prefix=""):
    if isinstance(value, list) and len(value) == 1 and isinstance(value[0], dict):
        value = value[0]
    if isinstance(value, dict):
        out = {}
        for key, child in value.items():
            out.update(flatten(child, f"{prefix}.{key}" if prefix else key))
        return out or ({prefix: None} if prefix else {})
    if isinstance(value, list) and any(isinstance(v, (dict, list)) for v in value):
        out = {}
        for i, child in enumerate(value):
            out.update(flatten(child, f"{prefix}.{i}"))
        return out
    return {prefix: value}


def classify(rtype, path):
    target = f"{rtype}.{path}"
    for pattern, cls, severity in RULES:
        if re.search(pattern, target):
            return cls, severity
    return "other", "review"


def findings(plan):
    """One finding per drifted attribute. `before` is the live value, `after` is the code."""
    changes = plan.get("resource_changes") if isinstance(plan, dict) else None
    if not isinstance(changes, list):
        raise PlanError("not a plan: expected the JSON from `terraform show -json tfplan`")
    if len(changes) > MAX_CHANGES:
        raise PlanError(f"plan has more than {MAX_CHANGES} resources")
    out = []
    for rc in changes:
        try:
            address, rtype = str(rc["address"]), str(rc["type"])
            change = rc["change"]
            actions = list(change["actions"])
        except (KeyError, TypeError) as exc:
            raise PlanError("a resource_changes entry lacks address, type or actions") from exc
        if actions in (["no-op"], ["read"]):
            continue
        if actions != ["update"]:
            destroys = "delete" in actions
            stateful = destroys and STATEFUL.search(rtype)
            out.append({
                "address": address, "path": "+".join(actions), "live": None, "code": None,
                "class": "data-protection" if stateful else "lifecycle",
                "severity": "block" if destroys else "review",
            })
            continue
        live, code = flatten(change.get("before") or {}), flatten(change.get("after") or {})
        for path in sorted(set(live) | set(code)):
            before, after = live.get(path), code.get(path)
            if before == after or (before in (None, "", [], {}) and after in (None, "", [], {})):
                continue
            cls, severity = classify(rtype, path)
            out.append({"address": address, "path": path, "live": before, "code": after,
                        "class": cls, "severity": severity})
    out.sort(key=lambda f: (RANK[f["severity"]], f["address"], f["path"]))
    for i, finding in enumerate(out, 1):
        finding["id"] = f"D{i}"
    return out
