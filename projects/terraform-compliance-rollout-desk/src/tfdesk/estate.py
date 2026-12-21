"""Builds the reviewed estate from the real Terraform files plus simulated live drift."""

from __future__ import annotations

import re
from pathlib import Path

from . import hclread

INFRA_ROOT = Path(__file__).resolve().parents[2] / "infra"
_REF = re.compile(r"^\$\{var\.(\w+)\}$")


def _resolve(value, inputs: dict, variables: dict, depth: int = 0):
    if depth > 5:
        return value
    if isinstance(value, str):
        m = _REF.match(value)
        if not m:
            return value
        name = m.group(1)
        if name in inputs:
            return _resolve(inputs[name], inputs, variables, depth + 1)
        if name in variables and "default" in variables[name]:
            return _resolve(variables[name]["default"], inputs, variables, depth + 1)
        return value
    if isinstance(value, list):
        return [_resolve(v, inputs, variables, depth + 1) for v in value]
    return value


def _flat(rtype: str, body: dict, inputs: dict, variables: dict) -> dict:
    r = lambda k: _resolve(body.get(k), inputs, variables)  # noqa: E731
    tags = r("tags")
    if rtype == "aws_security_group":
        ingress = body.get("ingress") or []
        cidrs: list[str] = []
        ports = []
        for blk in ingress:
            c = _resolve(blk.get("cidr_blocks", []), inputs, variables)
            cidrs += c if isinstance(c, list) else [str(c)]
            ports.append(_resolve(blk.get("from_port"), inputs, variables))
        return {"ingress_cidr": ",".join(cidrs), "ingress_port": ports[0] if ports else None, "tags": tags}
    if rtype == "aws_flow_log":
        return {"traffic_type": r("traffic_type"), "log_destination": r("log_destination"), "tags": tags}
    if rtype == "aws_kms_key":
        return {"description": r("description"), "enable_key_rotation": r("enable_key_rotation"), "deletion_window_in_days": r("deletion_window_in_days"), "tags": tags}
    if rtype == "aws_db_instance":
        return {
            "identifier": r("identifier"), "engine": r("engine"), "instance_class": r("instance_class"),
            "storage_encrypted": r("storage_encrypted"), "kms_key_id": r("kms_key_id"),
            "backup_retention_period": r("backup_retention_period"), "multi_az": r("multi_az"),
            "deletion_protection": r("deletion_protection"), "publicly_accessible": r("publicly_accessible"),
            "tags": tags,
        }
    if rtype == "aws_s3_bucket":
        return {"bucket": r("bucket"), "tags": tags}
    if rtype == "aws_s3_bucket_versioning":
        vc = (body.get("versioning_configuration") or [{}])[0] if isinstance(body.get("versioning_configuration"), list) else {}
        return {"bucket": r("bucket"), "status": _resolve(vc.get("status"), inputs, variables)}
    if rtype == "aws_s3_bucket_public_access_block":
        return {k: r(k) for k in ("bucket", "block_public_acls", "block_public_policy", "ignore_public_acls", "restrict_public_buckets")}
    if rtype == "aws_s3_bucket_server_side_encryption_configuration":
        rule = (body.get("rule") or [{}])[0]
        dflt = (rule.get("apply_server_side_encryption_by_default") or [{}])[0]
        return {
            "bucket": r("bucket"),
            "sse_algorithm": _resolve(dflt.get("sse_algorithm"), inputs, variables),
            "kms_master_key_id": _resolve(dflt.get("kms_master_key_id"), inputs, variables),
        }
    if rtype == "aws_eks_cluster":
        vpc = (body.get("vpc_config") or [{}])[0]
        enc = (body.get("encryption_config") or [{}])[0]
        provider = (enc.get("provider") or [{}])[0]
        return {
            "name": r("name"), "version": r("version"),
            "endpoint_private_access": _resolve(vpc.get("endpoint_private_access"), inputs, variables),
            "endpoint_public_access": _resolve(vpc.get("endpoint_public_access"), inputs, variables),
            "kms_key_arn": _resolve(provider.get("key_arn"), inputs, variables),
            "enabled_cluster_log_types": r("enabled_cluster_log_types"),
            "tags": tags,
        }
    if rtype == "aws_eks_node_group":
        return {"cluster_name": r("cluster_name"), "node_group_name": r("node_group_name"), "instance_type": r("instance_type"), "desired_size": r("desired_size"), "tags": tags}
    if rtype == "aws_cloudwatch_log_group":
        return {"name": r("name"), "retention_in_days": r("retention_in_days"), "tags": tags}
    if rtype == "aws_iam_role":
        return {"name": r("name"), "assume_role_policy": r("assume_role_policy"), "tags": tags}
    if rtype == "aws_iam_role_policy":
        return {"name": r("name"), "role": r("role"), "policy": r("policy")}
    if rtype == "aws_lb":
        logs = (body.get("access_logs") or [{}])[0]
        return {
            "name": r("name"), "load_balancer_type": r("load_balancer_type"),
            "access_logs_bucket": _resolve(logs.get("bucket"), inputs, variables),
            "access_logs_enabled": _resolve(logs.get("enabled"), inputs, variables), "tags": tags,
        }
    if rtype == "aws_lb_target_group":
        return {"name": r("name"), "port": r("port"), "protocol": r("protocol"), "tags": tags}
    if rtype == "aws_lb_listener_rule":
        return {"priority": r("priority"), "tags": tags}
    return {k: _resolve(v, inputs, variables) for k, v in body.items() if isinstance(v, (str, int, float, bool))}


def load_state(infra_root: Path | None = None) -> dict:
    root = infra_root or INFRA_ROOT
    mods = hclread.load_infra(root)
    resources: list[dict] = []
    for mod_name in sorted(mods):
        mod = mods[mod_name]
        for res in mod["resources"]:
            addr = f"module.{mod_name}.{res['type']}.{res['name']}" if mod_name else f"{res['type']}.{res['name']}"
            resources.append({
                "addr": addr, "type": res["type"], "name": res["name"], "module": mod_name,
                "file": res["file"], "attrs": _flat(res["type"], res["attrs"], mod["inputs"], mod["variables"]),
            })
    return {"modules": mods, "resources": resources}


LOADED = load_state()
STATE = LOADED["resources"]
MODULES = LOADED["modules"]

INJECTIONS = [
    {
        "id": "ssh-open",
        "label": "SSH on the admin security group opened to 0.0.0.0/0 in the console",
        "kind": "change",
        "addr": "module.network.aws_security_group.admin",
        "attrs": {"ingress_cidr": "0.0.0.0/0"},
        "severity": "high",
        "why": "SSH is reachable from the whole internet. The reviewed module allows only the operator /24.",
        "fix": "apply",
        "remediation": {
            "type": "apply", "text": "terraform apply reverts ingress to 10.0.8.0/24 (the reviewed value).",
            "file": "infra/modules/network/main.tf", "old": 'cidr_blocks = ["10.0.8.0/24"]', "new": 'cidr_blocks = ["0.0.0.0/0"]',
        },
    },
    {
        "id": "backup-short",
        "label": "Database backup retention cut from 14 days to 1 day by hand",
        "kind": "change",
        "addr": "module.data.aws_db_instance.imaging",
        "attrs": {"backup_retention_period": 1},
        "severity": "high",
        "why": "The recovery window shrank to one day; the reviewed configuration keeps 14 days of backups.",
        "fix": "apply",
        "remediation": {
            "type": "apply", "text": "terraform apply restores backup_retention_period = 14.",
            "file": "infra/modules/data/main.tf", "old": "backup_retention_period = 14", "new": "backup_retention_period = 1",
        },
    },
    {
        "id": "nodes-scaled",
        "label": "EKS node group scaled from 6 to 9 nodes in the console",
        "kind": "change",
        "addr": "module.cluster.aws_eks_node_group.apps",
        "attrs": {"desired_size": 9},
        "severity": "low",
        "why": "Harmless load today, but the next apply silently takes it back and evicts pods. Decide and write it into the module.",
        "fix": "codify",
        "remediation": {
            "type": "codify", "text": "Change the module input in a reviewed PR so apply keeps the new size.",
            "file": "infra/main.tf", "old": "desired_node_size = 6", "new": "desired_node_size = 9",
        },
    },
    {
        "id": "lb-logs-off",
        "label": "Load balancer access logging disabled during a debug session",
        "kind": "change",
        "addr": "module.delivery.aws_lb.api",
        "attrs": {"access_logs_enabled": False},
        "severity": "medium",
        "why": "Request logs stop reaching the audit bucket, so access to PHI endpoints cannot be reviewed.",
        "fix": "apply",
        "remediation": {
            "type": "apply", "text": "terraform apply turns access_logs.enabled back on.",
            "file": "infra/modules/delivery/main.tf", "old": "enabled = true", "new": "enabled = false",
        },
    },
    {
        "id": "orphan-bucket",
        "label": "A bucket was created by hand for a temporary export and is not in any state file",
        "kind": "unmanaged",
        "addr": "aws_s3_bucket.tmp-export-2026",
        "type": "aws_s3_bucket",
        "attrs": {"bucket": "tmp-export-2026", "versioning_status": "Suspended", "public_access_block": False, "sse_algorithm": "none", "tags": {}},
        "severity": "medium",
        "why": "No owner, no public-access block, no encryption, outside review. Import it into a module or delete it.",
        "fix": "import",
        "remediation": {
            "type": "import",
            "text": "terraform import aws_s3_bucket.tmp_export_2026 tmp-export-2026, then add it to a module with the public access block, versioning and KMS encryption set.",
            "file": "infra/modules/data/main.tf", "old": "# no tmp-export-2026 resource",
            "new": 'resource "aws_s3_bucket" "tmp_export_2026" {\n  bucket = "tmp-export-2026"\n}',
        },
    },
]

IDS = [i["id"] for i in INJECTIONS]
BY_ID = {i["id"]: i for i in INJECTIONS}
BY_ADDR = {i["addr"]: i for i in INJECTIONS}
LIVE_BASE = {r["addr"]: dict(r["attrs"]) for r in STATE}


def live_with(active: list[str]) -> dict[str, dict]:
    live = {a: dict(v) for a, v in LIVE_BASE.items()}
    for inj in INJECTIONS:
        if inj["id"] not in active:
            continue
        if inj["kind"] == "change":
            live[inj["addr"]].update(inj["attrs"])
        else:
            live[inj["addr"]] = dict(inj["attrs"])
    return live


def effective_resources(active: list[str]) -> list[dict]:
    live = live_with(active)
    out = []
    for addr, attrs in live.items():
        if addr in BY_ADDR and BY_ADDR[addr]["kind"] == "unmanaged":
            out.append({"addr": addr, "type": BY_ADDR[addr]["type"], "attrs": attrs})
        else:
            src = next((r for r in STATE if r["addr"] == addr), None)
            if src:
                out.append({"addr": addr, "type": src["type"], "attrs": attrs})
    return out
