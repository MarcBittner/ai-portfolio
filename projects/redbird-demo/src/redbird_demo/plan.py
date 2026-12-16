"""Summarise a `terraform show -json` plan: adds, changes, destroys, blast radius and drift."""
from __future__ import annotations

import json

DATA_TYPES = {"aws_db_instance", "aws_efs_file_system", "aws_s3_bucket"}


def display(value: object) -> str:
    return "unset" if value is None else json.dumps(value)


def summarize(plan: dict, deps: dict[str, list[str]]) -> dict:
    adds, changes, destroys = [], [], []
    for rc in plan["resource_changes"]:
        acts = rc["change"]["actions"]
        if "create" in acts:
            adds.append(rc["address"])
        if "update" in acts:
            changes.append(rc["address"])
        if "delete" in acts:
            destroys.append(rc["address"])
    touched = set(adds) | set(changes) | set(destroys)
    blast = set(touched)
    grew = True
    while grew:
        grew = False
        for addr, needs in deps.items():
            if addr not in blast and any(n in blast for n in needs):
                blast.add(addr)
                grew = True
    drift = []
    for d in plan.get("resource_drift", []):
        diff = {k: {"live": d["change"]["before"].get(k), "code": d["change"]["after"].get(k),
                    "live_text": display(d["change"]["before"].get(k)), "code_text": display(d["change"]["after"].get(k))}
                for k in d["change"]["after"] if d["change"]["before"].get(k) != d["change"]["after"].get(k)}
        drift.append({"address": d["address"], "diff": diff})
    data_destroys = [a for a in destroys if any(t in a for t in ("db_instance", "efs_file_system", "s3_bucket."))]
    return {
        "terraform_version": plan["terraform_version"],
        "adds": adds, "changes": changes, "destroys": destroys,
        "counts": {"add": len(adds), "change": len(changes), "destroy": len(destroys)},
        "blast_radius": sorted(blast), "blast_radius_size": len(blast), "resources_total": len(deps),
        "drift": drift, "drifted": bool(drift),
        "destroys_data": bool(data_destroys), "passed": not data_destroys,
    }
