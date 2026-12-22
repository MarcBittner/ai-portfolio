"""Checks a `terraform show -json` plan against standards.json, the file the Terraform module also reads."""
import json
from pathlib import Path

HERE = Path(__file__).parent
STANDARDS = json.loads((HERE / "standards.json").read_text())
PLANS = {
    "compliant": "Bid gateway, built from the shared module",
    "hand_written": "Frequency capper, written by hand",
}


def load_plan(name):
    if name not in PLANS:
        raise KeyError(name)
    return json.loads((HERE / "plans" / f"{name}.json").read_text())


def _tags(after, rtype):
    if rtype == "aws_autoscaling_group":
        return {t["key"]: t["value"] for t in after.get("tag") or []}
    tags = {}
    for spec in after.get("tag_specifications") or []:
        if spec.get("resource_type") == "instance":
            tags = spec.get("tags") or {}
    return tags


def check(plan, standards=STANDARDS):
    results = []

    def add(address, rule, ok, detail):
        results.append({"resource": address, "rule": rule, "ok": bool(ok), "detail": detail})

    for rc in plan.get("resource_changes", []):
        rtype, address = rc.get("type"), rc.get("address", "?")
        after = (rc.get("change") or {}).get("after")
        if after is None or rtype not in ("aws_launch_template", "aws_autoscaling_group"):
            continue
        tags = _tags(after, rtype)
        missing = [t for t in standards["required_tags"] if not tags.get(t)]
        add(address, "Cost tags", not missing, f"missing {', '.join(missing)}" if missing else "team, service and env set")
        if rtype == "aws_launch_template":
            kind = after.get("instance_type") or ""
            add(address, "Instance family", kind.split(".")[0] in standards["instance_families"],
                f"{kind or 'none'}; approved: {', '.join(standards['instance_families'])}")
            for mapping in after.get("block_device_mappings") or []:
                for ebs in mapping.get("ebs") or []:
                    add(address, "Volume type", ebs.get("volume_type") == standards["volume_type"],
                        f"{ebs.get('volume_type') or 'default'}; standard is {standards['volume_type']}")
                    add(address, "Encryption", str(ebs.get("encrypted")).lower() == "true",
                        "encrypted" if str(ebs.get("encrypted")).lower() == "true" else "not encrypted")
        elif tags.get("env") == "prod":
            size = after.get("min_size") or 0
            zones = len(after.get("availability_zones") or [])
            add(address, "Production capacity", size >= standards["prod_min_instances"],
                f"minimum {size}; needs {standards['prod_min_instances']}")
            add(address, "Zone resilience", zones >= standards["prod_min_zones"],
                f"{zones} zone(s); needs {standards['prod_min_zones']}")
    return results
