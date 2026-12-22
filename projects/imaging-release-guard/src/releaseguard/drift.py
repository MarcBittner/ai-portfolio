import copy

from . import plan, policy

# Invented console edits, applied on top of the reviewed plan to stand in for a live AWS reading.
HAND_EDITS = [
    {
        "id": "reports-public",
        "service": "report-delivery",
        "address": "module.reports.aws_s3_bucket_public_access_block.this",
        "path": ["block_public_policy"],
        "live": False,
        "title": "Public access block switched off on report storage",
        "why": "A bucket policy could now make patient imaging reports public.",
    },
    {
        "id": "backups-short",
        "service": "order-intake",
        "address": "module.orders_db.aws_db_instance.this",
        "path": ["backup_retention_period"],
        "live": 1,
        "title": "Order database backups cut to one day",
        "why": "A bad write found on Monday could not be restored to Friday.",
    },
    {
        "id": "gateway-open",
        "service": "imaging-gateway",
        "address": 'module.service["imaging-gateway"].aws_security_group.tasks',
        "path": ["ingress", 0, "cidr_blocks"],
        "live": ["0.0.0.0/0"],
        "title": "Imaging gateway port opened to the internet",
        "why": "The port that receives scan data is reachable from anywhere.",
    },
]
EDIT_IDS = {e["id"] for e in HAND_EDITS}


def _get(values, path):
    for key in path:
        values = values[key]
    return values


def live_reading(reverted: set[str]) -> dict[str, dict]:
    live = copy.deepcopy(plan.resources())
    for edit in HAND_EDITS:
        if edit["id"] not in reverted:
            _get(live[edit["address"]]["values"], edit["path"][:-1])[edit["path"][-1]] = edit["live"]
    return live


def _changed(code, live, prefix=""):
    if isinstance(code, dict) and isinstance(live, dict):
        for key in sorted(code.keys() | live.keys()):
            yield from _changed(code.get(key), live.get(key), f"{prefix}.{key}" if prefix else key)
    elif isinstance(code, list) and isinstance(live, list) and len(code) == len(live) and any(isinstance(x, dict) for x in code):
        for i, pair in enumerate(zip(code, live, strict=True)):
            yield from _changed(*pair, f"{prefix}[{i}]")
    elif code != live:
        yield prefix, code, live


def compare(code: dict[str, dict], live: dict[str, dict]) -> list[dict]:
    found = []
    for address, res in code.items():
        if address not in live:
            found.append({"address": address, "attribute": "(resource)", "code": "present", "live": "deleted"})
            continue
        for attribute, want, got in _changed(res["values"], live[address]["values"]):
            found.append({"address": address, "attribute": attribute, "code": want, "live": got})
    return found


def check(reverted: set[str]) -> dict:
    code, live = plan.resources(), live_reading(reverted)
    by_address = {e["address"]: e for e in HAND_EDITS}
    findings = []
    for diff in compare(code, live):
        edit = by_address[diff["address"]]
        findings.append(diff | {k: edit[k] for k in ("id", "service", "title", "why")} | {"fix": f"terraform apply -target='{diff['address']}'"})
    return {
        "resources": len(code),
        "findings": findings,
        "blocked": sorted({f["service"] for f in findings}),
        "plan_checks": policy.evaluate(code),
        "live_checks": policy.evaluate(live),
    }
