"""Drift: what Terraform declares against what the account snapshot shows, plus patch debt."""

from __future__ import annotations

from . import controls

WATCHED = ("storage_encrypted", "encrypted", "publicly_accessible", "backup_retention_period", "retention_in_days", "cidr_blocks", "acl", "kms_key_id", "tags")


def _index(items: list[dict]) -> dict[str, dict]:
    if not isinstance(items, list) or not all(isinstance(i, dict) and "address" in i and "type" in i for i in items):
        raise controls.BadInput("each resource needs address and type")
    return {i["address"]: i for i in items}


def compare(declared: list[dict], live: list[dict]) -> dict:
    d, l = _index(declared), _index(live)
    drift = []
    for addr, res in d.items():
        if addr not in l:
            drift.append({"address": addr, "kind": "missing", "detail": "declared but not found in the account"})
            continue
        for k in WATCHED:
            if res.get("after", {}).get(k) != l[addr].get("after", {}).get(k):
                drift.append({"address": addr, "kind": "changed", "detail": f"{k}: declared {res.get('after', {}).get(k)!r}, live {l[addr].get('after', {}).get(k)!r}"})
    for addr in l:
        if addr not in d:
            drift.append({"address": addr, "kind": "unmanaged", "detail": "exists in the account, not in Terraform"})
    findings, checked = [], 0
    for addr, res in l.items():
        checked += 1
        findings += controls.check_resource(addr, res["type"], res.get("after", {}))
    patch = sorted(
        ({"address": a, "ami_age_days": r["after"]["ami_age_days"]} for a, r in l.items() if r["type"] == "aws_instance" and r.get("after", {}).get("ami_age_days", 0) > controls.MAX_AMI_AGE_DAYS),
        key=lambda x: -x["ami_age_days"],
    )
    rep = controls.report(findings, checked)
    return {**rep, "drift": drift, "patch_queue": patch, "verdict": "audit-ready" if not findings and not drift else "not audit-ready"}
