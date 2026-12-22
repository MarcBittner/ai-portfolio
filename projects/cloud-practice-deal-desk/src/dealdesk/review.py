"""The practice's reference architecture standards, applied to a proposed Terraform design."""
import re

from .terraform import blocks

STANDARDS = [
    ("SEC-1", "Security", "blocker", "Data stores are encrypted at rest"),
    ("SEC-2", "Security", "blocker", "Only ports 80 and 443 are open to the internet"),
    ("SEC-3", "Security", "blocker", "No IAM policy allows every action"),
    ("SEC-4", "Security", "blocker", "No password is written in the code"),
    ("SCA-1", "Scalability", "blocker", "Databases run in more than one availability zone"),
    ("SCA-2", "Scalability", "blocker", "Container node groups keep at least two nodes"),
    ("QUA-1", "Quality", "blocker", "State is stored remotely"),
    ("QUA-2", "Quality", "warning", "Provider versions are pinned"),
    ("QUA-3", "Quality", "warning", "Cluster control plane logging is on"),
    ("COST-1", "Cost", "warning", "Default tags name an owner and a cost center"),
    ("COST-2", "Cost", "warning", "Instances larger than 2xlarge are justified"),
]
META = {s[0]: {"id": s[0], "area": s[1], "severity": s[2], "standard": s[3]} for s in STANDARDS}


def _is(body: str, key: str, value: str) -> bool:
    return bool(re.search(rf"\b{key}\s*=\s*{value}\b", body))


def review(design: str) -> list[dict]:
    try:
        top = blocks(design)
    except ValueError as err:
        return [{"id": "PARSE", "area": "Quality", "severity": "blocker", "standard": "The design can be read",
                 "where": "file", "fix": str(err)}]
    found: list[dict] = []

    def add(rule: str, where: str, fix: str) -> None:
        found.append(META[rule] | {"where": where, "fix": fix})

    resources = [b for b in top if b["kind"] == "resource" and len(b["labels"]) == 2]
    if not resources:
        add("QUA-1", "file", "The design declares no resources")
    for b in resources:
        kind, body = b["labels"][0], b["body"]
        where = f"{kind}.{b['labels'][1]}"
        if kind == "aws_db_instance":
            if not _is(body, "storage_encrypted", "true"):
                add("SEC-1", where, "Set storage_encrypted = true")
            if not _is(body, "multi_az", "true"):
                add("SCA-1", where, "Set multi_az = true")
        if kind == "aws_ebs_volume" and not _is(body, "encrypted", "true"):
            add("SEC-1", where, "Set encrypted = true")
        if kind == "aws_security_group":
            for rule in [n for n in blocks(body) if n["kind"] == "ingress"]:
                port = re.search(r"from_port\s*=\s*(\d+)", rule["body"])
                last = re.search(r"to_port\s*=\s*(\d+)", rule["body"])
                web = port and last and port[1] == last[1] and port[1] in ("80", "443")
                if re.search(r'"(0\.0\.0\.0/0|::/0)"', rule["body"]) and not web:
                    add("SEC-2", where, f"Port {port[1] if port else '?'} is open to 0.0.0.0/0; limit it to your network")
        if kind.startswith("aws_iam") and re.search(r'"?Action"?\s*[=:]\s*(\[\s*)?"\*"', body):
            add("SEC-3", where, 'Replace Action "*" with the actions the workload needs')
        if re.search(r'\bpassword\s*=\s*"', body):
            add("SEC-4", where, "Use manage_master_user_password or a secrets manager")
        if kind == "aws_eks_node_group":
            low = re.search(r"min_size\s*=\s*(\d+)", body)
            if not low or int(low[1]) < 2:
                add("SCA-2", where, "Set min_size to 2 or more")
        if kind == "aws_eks_cluster" and "enabled_cluster_log_types" not in body:
            add("QUA-3", where, "Set enabled_cluster_log_types")
        if re.search(r"\.(4|8|12|16|24|32|48)xlarge", body):
            add("COST-2", where, "Start smaller and scale on measured load")

    settings = "".join(b["body"] for b in top if b["kind"] == "terraform")
    if not re.search(r'\bbackend\s+"', settings):
        add("QUA-1", "terraform", "Add a remote backend")
    if not re.search(r'\bversion\s*=\s*"', settings):
        add("QUA-2", "terraform", "Pin provider versions in required_providers")
    providers = "".join(b["body"] for b in top if b["kind"] == "provider")
    if not all(tag in providers for tag in ("owner", "cost_center")):
        add("COST-1", "provider", "Add default_tags with owner and cost_center")
    return found
