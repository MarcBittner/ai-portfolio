from __future__ import annotations

STATE = [
    {"addr": "module.network.aws_security_group.web", "type": "aws_security_group", "attrs": {"ingress_cidr": "10.0.0.0/16", "ingress_port": 443, "tags.owner": "platform"}},
    {"addr": "module.network.aws_security_group.admin", "type": "aws_security_group", "attrs": {"ingress_cidr": "10.0.8.0/24", "ingress_port": 22, "tags.owner": "platform"}},
    {"addr": "module.data.aws_db_instance.orders", "type": "aws_db_instance", "attrs": {"backup_retention_period": 14, "multi_az": True, "storage_encrypted": True, "tags.owner": "data"}},
    {"addr": "module.data.aws_s3_bucket.exports", "type": "aws_s3_bucket", "attrs": {"versioning": True, "public_access_block": True, "tags.owner": "data"}},
    {"addr": "module.cluster.aws_eks_node_group.apps", "type": "aws_eks_node_group", "attrs": {"desired_size": 6, "instance_type": "m6i.xlarge", "tags.owner": "platform"}},
    {"addr": "module.cluster.aws_iam_role.deployer", "type": "aws_iam_role", "attrs": {"policy": "deploy-scoped", "tags.owner": "platform"}},
]

LIVE_BASE = {r["addr"]: dict(r["attrs"]) for r in STATE}

INJECTIONS = [
    {
        "id": "ssh-open",
        "label": "Someone opened SSH to the internet during an incident",
        "kind": "change",
        "addr": "module.network.aws_security_group.admin",
        "attrs": {"ingress_cidr": "0.0.0.0/0"},
        "severity": "high",
        "why": "Admin port reachable from anywhere. Compliance scanners flag this at once.",
        "fix": "apply",
    },
    {
        "id": "backup-short",
        "label": "Database backup retention cut from 14 to 1 day by hand",
        "kind": "change",
        "addr": "module.data.aws_db_instance.orders",
        "attrs": {"backup_retention_period": 1},
        "severity": "high",
        "why": "Recovery window shrank; breaks the retention control.",
        "fix": "apply",
    },
    {
        "id": "nodes-scaled",
        "label": "Node group scaled from 6 to 9 nodes in the console",
        "kind": "change",
        "addr": "module.cluster.aws_eks_node_group.apps",
        "attrs": {"desired_size": 9},
        "severity": "low",
        "why": "Harmless today, but the next apply silently scales it back and evicts pods.",
        "fix": "codify",
    },
    {
        "id": "orphan-bucket",
        "label": "A bucket was created by hand and is not in any state file",
        "kind": "unmanaged",
        "addr": "aws_s3_bucket.tmp-export-2026",
        "type": "aws_s3_bucket",
        "attrs": {"versioning": False, "public_access_block": False, "tags.owner": ""},
        "severity": "medium",
        "why": "No owner, no encryption policy, no public-access block, outside review.",
        "fix": "import",
    },
]

IDS = [i["id"] for i in INJECTIONS]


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
