"""Remediation options for a finding. Code builds each option as a list of operations, re-runs the policy engine on the patched state,
measures the blast radius and ranks them. Nothing here calls a model."""

from __future__ import annotations

import copy

from . import hcl
from .aws import VPC_CIDR, State, drift
from .rules import MAX_PROMPT_RETENTION_DAYS, evaluate

MAX_SERVICES = 1
MAX_DISTRICTS = 1


def _set(state: State, rid: str, path: str, value) -> None:
    node = state[rid]
    parts = path.split(".")
    for p in parts[:-1]:
        node = node[p]
    node[parts[-1]] = value


def apply(state: State, ops: list[dict]) -> State:
    out = copy.deepcopy(state)
    for op in ops:
        if op["op"] == "set":
            _set(out, op["id"], op["path"], copy.deepcopy(op["value"]))
        elif op["op"] == "delete":
            out.pop(op["id"], None)
        else:
            out[op["id"]] = copy.deepcopy(op["resource"])
    return out


def _opt(oid: str, title: str, kind: str, ops: list[dict], pref: int, why: str, services: int = 0, districts: int = 0, reversible: bool = True) -> dict:
    return {"id": oid, "title": title, "kind": kind, "ops": ops, "preference": pref, "why": why, "services_disrupted": services, "districts_disrupted": districts, "reversible": reversible}


def _s(rid: str, path: str, value) -> dict:
    return {"op": "set", "id": rid, "path": path, "value": value}


def options(desired: State, actual: State, f: dict) -> list[dict]:
    rid, rule = f["resource"], f["rule"]
    managed = rid in desired
    drift_kind = "revert-drift" if managed else "unmanaged-edit"
    if rule == "s3-public-exposure":
        return [
            _opt("restore-block", "Turn the public access block back on", drift_kind, [_s(rid, "public_access_block", True)], 1,
                 "The console edit is not in the module; restoring the declared setting removes the exposure and nothing else."),
            _opt("add-deny-policy", "Add a bucket policy that denies anonymous reads", "unmanaged-edit", [_s(rid, "policy_deny_anonymous", True)], 2,
                 "A second layer, but the access block stays off, so the finding remains and the setting is still outside the code."),
            _opt("recreate-bucket", "Delete and recreate the bucket", drift_kind, [{"op": "delete", "id": rid}], 3,
                 "Removes the exposure by destroying the student records in it.", services=2, districts=1, reversible=False),
        ]
    if rule == "sg-open-ingress":
        keep = [i for i in actual[rid]["ingress"] if i["cidr"] != "0.0.0.0/0"]
        vpc = [{**i, "cidr": VPC_CIDR} if i["cidr"] == "0.0.0.0/0" else i for i in actual[rid]["ingress"]]
        return [
            _opt("remove-rule", "Remove the world-open rule", drift_kind, [_s(rid, "ingress", keep)], 1, "The rule was added by hand during an incident; the module only allows the VPC."),
            _opt("narrow-to-vpc", "Keep the rule but limit it to the VPC range", "unmanaged-edit", [_s(rid, "ingress", vpc)], 2, "Closes the exposure but leaves a duplicate rule outside the code."),
            _opt("delete-group", "Delete the security group", drift_kind, [{"op": "delete", "id": rid}], 3, "Also cuts every service that reaches the database.", services=3, districts=2),
        ]
    if rule == "iam-cross-district":
        sts = copy.deepcopy(actual[rid]["statements"])
        for st in sts:
            st["district_tag_condition"] = True
        return [
            _opt("restore-tag-condition", "Restore the district tag condition on the statement", drift_kind, [_s(rid, "statements", sts)], 1,
                 "Each request then runs with the asking district's session tag and can read only that district's bucket."),
            _opt("add-deny-statement", "Add a deny for the second district", "unmanaged-edit",
                 [_s(rid, "statements", [*actual[rid]["statements"], {"effect": "Deny", "actions": ["s3:GetObject"], "resources": [], "district_tag_condition": False}])], 2,
                 "An empty deny does not stop the allow; the finding stays."),
            _opt("delete-role", "Delete the assistant role", drift_kind, [{"op": "delete", "id": rid}], 3, "Removes the access and the assistant with it, for every district.", services=1, districts=2),
        ]
    if rule == "kms-rotation":
        return [
            _opt("enable-rotation", "Enable annual key rotation in the module", "module-change", [_s(rid, "rotation", True)], 1, "Rotation keeps old key versions for decrypt; nothing is re-encrypted."),
            _opt("replace-key", "Create a new key and re-encrypt every student bucket", "module-change", [{"op": "delete", "id": rid}], 2,
                 "Cleans the history too, but touches every district's data and cannot be undone once the old key is scheduled for deletion.", services=2, districts=2, reversible=False),
        ]
    if rule == "llm-prompt-logs":
        return [
            _opt("redact-encrypt-30d", f"Redact PII, use the logs key, keep {MAX_PROMPT_RETENTION_DAYS} days", "module-change",
                 [_s(rid, "redaction", True), _s(rid, "kms_key", "aws_kms_key.logs"), _s(rid, "retention_days", MAX_PROMPT_RETENTION_DAYS)], 1,
                 "Teachers' questions often name students; redacting before storage and expiring them limits what a leak can expose."),
            _opt("retention-only", f"Set {MAX_PROMPT_RETENTION_DAYS}-day retention only", "module-change", [_s(rid, "retention_days", MAX_PROMPT_RETENTION_DAYS)], 2,
                 "Shorter retention helps, but the names stay in clear text under no customer key, so the finding stays."),
            _opt("delete-log-group", "Delete the prompt log group", "module-change", [{"op": "delete", "id": rid}], 3,
                 "Removes the evidence trail for the assistant; history cannot be recovered.", services=1, reversible=False),
        ]
    if rule == "llm-injection-guard":
        return [
            _opt("guardrail-block", "Set the injection guardrail to block and quarantine flagged text", "module-change", [_s(rid, "guardrail", "block")], 1,
                 "Flagged student-written text is withheld from the model; the teacher sees that it was withheld."),
            _opt("guardrail-detect", "Set the guardrail to detect only", "module-change", [_s(rid, "guardrail", "detect")], 2,
                 "Raises an alert but still passes the text to the model, so an instruction hidden in it can act."),
        ]
    if rule == "s3-hygiene":
        return [
            _opt("versioning-and-logging", "Enable versioning and access logging in the module", "module-change", [_s(rid, "versioning", True), _s(rid, "access_logging", True)], 1,
                 "Gives the bucket the same controls as the other district's."),
            _opt("versioning-only", "Enable versioning only", "module-change", [_s(rid, "versioning", True)], 2, "Leaves reads of student records unlogged, so the finding stays."),
        ]
    return []


def gate(opt: dict) -> dict:
    reasons = []
    if opt["services_disrupted"] > MAX_SERVICES:
        reasons.append(f"disrupts {opt['services_disrupted']} services (limit {MAX_SERVICES})")
    if opt["districts_disrupted"] > MAX_DISTRICTS:
        reasons.append(f"touches {opt['districts_disrupted']} districts (limit {MAX_DISTRICTS})")
    if not opt["reversible"]:
        reasons.append("cannot be rolled back")
    return {"allowed": not reasons, "reasons": reasons}


def _path(kind: str, rtype: str) -> str:
    return f"{'modules/student-data-baseline' if kind == 'module-change' else 'envs/prod'}/{rtype.removeprefix('aws_')}.tf"


def _plan(ops: list[dict]) -> str:
    add = sum(o["op"] == "add" for o in ops)
    dele = sum(o["op"] == "delete" for o in ops)
    chg = len({o["id"] for o in ops if o["op"] == "set"})
    return f"Plan: {add} to add, {chg} to change, {dele} to destroy."


def assess(desired: State, actual: State, f: dict, opt: dict) -> dict:
    new_actual = apply(actual, opt["ops"])
    new_desired = apply(desired, opt["ops"]) if opt["kind"] == "module-change" else desired
    before = {x["id"] for x in evaluate(actual)}
    after = {x["id"] for x in evaluate(new_actual)}
    touched = {o["id"] for o in opt["ops"]}
    left = [d["resource"] for d in drift(new_desired, new_actual) if d["resource"] in touched]
    diff = "".join(hcl.unified(_path(opt["kind"], (actual.get(i) or new_actual[i])["type"]), hcl.render(actual.get(i)), hcl.render(new_actual.get(i)))
                   for i in dict.fromkeys(o["id"] for o in opt["ops"]) if actual.get(i) != new_actual.get(i))
    return {
        "id": opt["id"], "title": opt["title"], "why": opt["why"], "kind": opt["kind"], "preference": opt["preference"],
        "cleared": f["id"] not in after, "introduced": sorted(after - before), "leaves_drift": bool(left),
        "blast": {"services_disrupted": opt["services_disrupted"], "districts_disrupted": opt["districts_disrupted"], "reversible": opt["reversible"], "resources_changed": len(touched), "plan": _plan(opt["ops"])},
        "gate": gate(opt), "diff": diff, "ops": opt["ops"],
    }


def rank_key(a: dict) -> tuple:
    return (not a["gate"]["allowed"], not a["cleared"], len(a["introduced"]), a["leaves_drift"], a["preference"])


def analyse(desired: State, actual: State, f: dict) -> dict:
    assessed = sorted((assess(desired, actual, f, o) for o in options(desired, actual, f)), key=rank_key)
    best = assessed[0] if assessed and not rank_key(assessed[0])[0] and assessed[0]["cleared"] and not assessed[0]["introduced"] else None
    return {"options": assessed, "recommended": best["id"] if best else None}


def pr_draft(f: dict, opt: dict, origin: str) -> dict:
    slug = f["resource"].split(".", 1)[-1].replace("_", "-")
    b = opt["blast"]
    where = "module change" if opt["kind"] == "module-change" else "revert to declared state" if opt["kind"] == "revert-drift" else "edit outside the module"
    body = [
        f"Finding: {f['title']} ({f['severity']}) on {f['resource']}; origin: {origin}; supports {', '.join(f['controls'])}.",
        f"Change type: {where}. {b['plan']}",
        f"Blast radius: {b['services_disrupted']} services disrupted, {b['districts_disrupted']} districts, reversible: {'yes' if b['reversible'] else 'no'}.",
        f"Policy re-test on the patched state: finding {'cleared' if opt['cleared'] else 'still present'}, {len(opt['introduced'])} new findings.",
        "Rollback: restore the previous state version and re-run the pipeline.",
    ]
    return {"branch": f"fix/{f['rule']}-{slug}", "title": f"{f['rule']}: {opt['title'][0].lower()}{opt['title'][1:]}", "body": body, "reviewers_required": 1 if b["reversible"] else 2}
