"""Remediation options for a finding. Code builds each option as a list of operations, re-runs the policy engine on the patched state,
measures the blast radius and ranks them. Nothing here calls a model."""

from __future__ import annotations

import copy

from . import hcl
from .rules import evaluate
from .site import VPN_CIDR, State, drift, total_properties

MAX_DISTRICTS = 50
MAX_SERVICES = 1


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


def _opt(id_, title, kind, ops, pref, why, properties=0, services=0, reversible=True) -> dict:
    return {"id": id_, "title": title, "kind": kind, "ops": ops, "preference": pref, "reversible": reversible, "properties_disrupted": properties, "services_disrupted": services, "why": why}


def _setop(rid: str, path: str, value) -> dict:
    return {"op": "set", "id": rid, "path": path, "value": value}


def options(desired: State, actual: State, f: dict) -> list[dict]:
    rid, rule, ev = f["resource"], f["rule"], f["evidence"]
    managed = rid in desired
    everyone = total_properties(actual)
    out: list[dict] = []
    if rule == "net-exposure":
        admin = [k for k, r in actual.items() if r["type"] == "security_group" and r["tier"] == "admin"]
        out = [
            _opt("remove-rule", "Remove the rule and let the module's VPN-only rule stand", "module-change" if managed else "revert-drift", [{"op": "delete", "id": rid}], 1,
                 "The rule is not in the module; it was added by hand while debugging an outage. Removing it restores the declared state."),
            _opt("narrow-source", "Keep the rule but limit its source to the VPN range", "unmanaged-edit", [_setop(rid, "src", [VPN_CIDR])], 2,
                 "Closes the exposure but leaves a hand-made rule outside the code, so the same drift can recur."),
            _opt("drop-all-admin-rules", "Remove every admin security-group rule", "revert-drift", [{"op": "delete", "id": k} for k in admin], 3,
                 "Also removes the VPN rule, so on-call loses its break-fix path to every cell.", properties=everyone, services=2),
        ]
    elif rule == "iam-wildcard":
        want = desired[rid]["statements"] if managed else []
        out = [
            _opt("restore-policy", "Restore the declared least-privilege policy", "revert-drift", [_setop(rid, "statements", want)], 1,
                 "The wildcard is not in the module; restoring the declared statements removes it and nothing else."),
            _opt("add-boundary", "Attach a permissions boundary and leave the policy", "unmanaged-edit", [_setop(rid, "boundary", "deny-iam-and-non-resident-buckets")], 2,
                 "Limits the damage but the role still declares s3:* on every resource, so the finding stays."),
            _opt("delete-role", "Delete the role", "revert-drift", [{"op": "delete", "id": rid}], 3,
                 "Removes the wildcard and also every nightly export that runs under this role.", properties=everyone, services=3),
        ]
    elif rule == "tenant-scope":
        bucket = ev["bucket"]
        out = [
            _opt("prefix-by-property-tag", "Scope reads to the caller's property prefix with a session tag", "module-change",
                 [_setop(rid, "statements", [{"actions": ["s3:GetObject"], "resource": bucket, "scope": "prefix"}])], 1,
                 "Each request can only read keys under its own property prefix, enforced by IAM and not by application code."),
            _opt("bucket-per-property", "Split the shared bucket into one bucket per property", "module-change",
                 [_setop(bucket, "multi_tenant", False), _setop(rid, "statements", [{"actions": ["s3:GetObject"], "resource": bucket, "scope": "prefix"}])], 2,
                 "Strongest isolation, but it copies every property's data and cannot be rolled back by a config change.", properties=everyone, services=1, reversible=False),
        ]
    elif rule == "s3-resident-data":
        strict = [_setop(rid, "encryption", "cmk"), _setop(rid, "kms_key", "kms_key.resident_data"), _setop(rid, "versioning", True), _setop(rid, "tls_only", True), _setop(rid, "access_logging", True)]
        out = [
            _opt("cmk-versioning-tls", "Customer-managed key, versioning, TLS-only policy and access logging", "module-change", strict, 1,
                 "Meets every control and every setting can be reversed by a code change."),
            _opt("compliance-lock", "Same, plus a seven-year compliance object lock", "module-change", [*strict, _setop(rid, "object_lock", {"mode": "compliance", "years": 7})], 2,
                 "A compliance lock cannot be removed by anyone for its whole term, so a mistake in a resident-data bucket is permanent.", reversible=False),
        ]
    elif rule == "rds-exposure":
        out = [
            _opt("make-private", "Set the database back to private", "revert-drift", [_setop(rid, "publicly_accessible", False)], 1,
                 "The public flag was switched on by hand; the module declares it private. Clients inside the VPC are unaffected."),
            _opt("restore-from-snapshot", "Destroy and restore the database from the last snapshot", "revert-drift", [_setop(rid, "publicly_accessible", False)], 2,
                 "Clears the finding but takes the database down for every property during the restore.", properties=everyone, services=2),
        ]
    elif rule == "llm-resident-data":
        out = [
            _opt("redact-and-guard", "Add PII redaction, an output guardrail and a per-property retrieval filter", "module-change",
                 [_setop(rid, "pii_redaction", True), _setop(rid, "output_guardrail", True), _setop(rid, "retrieval_tenant_filter", True)], 1,
                 "Resident identifiers are replaced before the prompt leaves the VPC, and a reply is checked before it is shown."),
            _opt("disable-assistant", "Switch the assistant off", "module-change", [{"op": "delete", "id": rid}], 2,
                 "Removes the risk and the feature for every property that uses it.", properties=actual[rid]["properties"], services=1),
        ]
    elif rule == "trail-coverage":
        resident = [k for k, r in actual.items() if r["type"] == "s3_bucket" and r["klass"] == "resident-data"]
        out = [
            _opt("data-events-and-validation", "Log data events for the resident buckets and turn on log file validation", "module-change", [_setop(rid, "data_events", resident), _setop(rid, "log_validation", True)], 1,
                 "Every read of resident data is recorded and tampering with the log is detectable."),
            _opt("validation-only", "Turn on log file validation only", "module-change", [_setop(rid, "log_validation", True)], 2,
                 "Cheaper, but reads of resident data are still not recorded, so the finding stays."),
        ]
    return out


def gate(opt: dict) -> dict:
    reasons = []
    if opt["properties_disrupted"] > MAX_DISTRICTS:
        reasons.append(f"disrupts {opt['properties_disrupted']} properties (limit {MAX_DISTRICTS})")
    if opt["services_disrupted"] > MAX_SERVICES:
        reasons.append(f"touches {opt['services_disrupted']} services (limit {MAX_SERVICES})")
    if not opt["reversible"]:
        reasons.append("cannot be rolled back")
    return {"allowed": not reasons, "reasons": reasons}


def _path(opt_kind: str, rtype: str) -> str:
    return f"{'modules/resident-platform' if opt_kind == 'module-change' else 'envs/prod-us'}/{rtype}.tf"


def _plan(ops: list[dict], actual: State) -> str:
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
    diff = "".join(hcl.unified(_path(opt["kind"], (actual.get(i) or new_actual[i])["type"]), hcl.render(actual.get(i)), hcl.render(new_actual.get(i))) for i in dict.fromkeys(o["id"] for o in opt["ops"]) if actual.get(i) != new_actual.get(i))
    return {
        "id": opt["id"], "title": opt["title"], "why": opt["why"], "kind": opt["kind"], "preference": opt["preference"],
        "cleared": f["id"] not in after, "introduced": sorted(after - before), "leaves_drift": bool(left),
        "blast": {"properties_disrupted": opt["properties_disrupted"], "services_disrupted": opt["services_disrupted"], "reversible": opt["reversible"], "resources_changed": len(touched), "plan": _plan(opt["ops"], actual)},
        "gate": gate(opt), "diff": diff, "ops": opt["ops"],
    }


def rank_key(a: dict) -> tuple:
    return (not a["gate"]["allowed"], not a["cleared"], len(a["introduced"]), a["leaves_drift"], a["preference"])


def analyse(desired: State, actual: State, f: dict) -> dict:
    """Assess every option, rank them, and name the recommended one (or none)."""
    assessed = sorted((assess(desired, actual, f, o) for o in options(desired, actual, f)), key=rank_key)
    best = assessed[0] if assessed and not rank_key(assessed[0])[0] and assessed[0]["cleared"] and not assessed[0]["introduced"] else None
    return {"options": assessed, "recommended": best["id"] if best else None}


def pr_draft(f: dict, opt: dict, origin: str) -> dict:
    slug = f["resource"].split(".", 1)[-1].replace("_", "-")
    b = opt["blast"]
    where = "module change" if opt["kind"] == "module-change" else "revert to declared state" if opt["kind"] == "revert-drift" else "edit outside the module"
    title = f"{f['rule']}: {opt['title'][0].lower()}{opt['title'][1:]}"
    body = [
        f"Finding: {f['title']} ({f['severity']}) on {f['resource']}; origin: {origin}.",
        f"Change type: {where}. {b['plan']}",
        f"Blast radius: {b['properties_disrupted']} properties disrupted, {b['services_disrupted']} services, reversible: {'yes' if b['reversible'] else 'no'}.",
        f"Policy re-test on the patched state: finding {'cleared' if opt['cleared'] else 'still present'}, {len(opt['introduced'])} new findings.",
        "Rollback: restore the previous state version and re-run the pipeline.",
    ]
    return {"branch": f"fix/{f['rule']}-{slug}", "title": title, "body": body, "reviewers_required": 1 if b["reversible"] else 2}
