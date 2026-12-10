"""Builds the Terraform, predicts the plan against what is running, and gives the verdict. No model involved."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass

from .mapping import KINDS, VERSIONING, Attr, Kind
from .template import UNRESOLVED, BadInput, resolve

STATES = {
    "ready": "Zero changes. Safe to import.",
    "changes": "Apply would change running infrastructure.",
    "blocked": "Apply would destroy and recreate something that is running.",
    "unverified": "Not checked against what is running.",
}


@dataclass
class Diff:
    attr: str
    code: object
    live: object
    replaces: bool


@dataclass
class Resource:
    logical_id: str
    address: str
    cfn_type: str
    import_id: str
    action: str  # import | update | replace | unverified
    holds_data: bool
    retain: bool
    diffs: list[Diff]
    values: dict
    notes: list[str]


def tf_name(logical_id: str) -> str:
    s = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", logical_id)
    s = re.sub(r"[^A-Za-z0-9_]", "_", s).lower()
    return s if re.match(r"[a-z_]", s) else f"r_{s}"


def _clean_tags(v):
    # the AWS provider ignores aws:* tags, including the ones CloudFormation adds
    return {k: x for k, x in v.items() if not k.startswith("aws:")} if isinstance(v, dict) else v


def _one(logical_id: str, address: str, cfn_type: str, body: dict, attrs: tuple[Attr, ...], holds_data: bool, props: dict, live: dict | None, adopt: bool) -> Resource:
    values = {a.tf: a.convert(props[a.cfn]) for a in attrs if a.cfn in props}
    diffs, notes = [], []
    if live is not None:
        for a in attrs:
            code = values.get(a.tf, a.default)
            running = live.get(a.tf, a.default)
            if a.tf == "tags":
                running = _clean_tags(running)
            if a.tf == "ingress" and isinstance(running, list):
                running = sorted(running, key=lambda x: (str(x.get("from_port")), str(x.get("cidr_blocks"))) if isinstance(x, dict) else ("", ""))
            if (a.tf not in values and a.default is None) or code == running:
                continue
            if adopt and a.tf in live:
                values[a.tf] = running
                notes.append(f"{a.tf}: code now says what is running ({show(running)}); the template said {show(code) if code != UNRESOLVED else 'a deploy-time value'}")
            else:
                diffs.append(Diff(a.tf, code, running, a.replaces))
    for k in [k for k, v in values.items() if v == UNRESOLVED and live is None]:
        notes.append(f"{k} is only known at deploy time")
    if live is None:
        action = "unverified"
    elif any(d.replaces for d in diffs):
        action = "replace"
    else:
        action = "update" if diffs else "import"
    import_id = str(live.get("id", "")) if live else ""
    return Resource(logical_id, address, cfn_type, import_id, action, holds_data, body.get("DeletionPolicy") == "Retain", diffs, values, notes)


def show(v) -> str:
    if v == []:
        return "none"
    if isinstance(v, list) and all(isinstance(r, dict) and "from_port" in r for r in v):
        return ", ".join(f"port {r['from_port']} from {'/'.join(map(str, r.get('cidr_blocks', []))) or 'a group'}" for r in v)
    return v if isinstance(v, str) else json.dumps(v, sort_keys=True)


def _risk(resources: list[Resource]) -> list[str]:
    """Things the import keeps exactly as they are and someone should fix afterwards, as a separate change."""
    out = []
    for r in resources:
        v = r.values
        for rule in v.get("ingress", []) if isinstance(v.get("ingress"), list) else []:
            if isinstance(rule, dict) and "0.0.0.0/0" in rule.get("cidr_blocks", []) and rule.get("from_port") not in (80, 443):
                out.append(f"{r.address}: port {rule.get('from_port')} is open to the whole internet")
        if r.cfn_type == "AWS::RDS::DBInstance":
            if v.get("deletion_protection") is not True:
                out.append(f"{r.address}: deletion protection is off")
            if v.get("multi_az") is not True:
                out.append(f"{r.address}: runs in a single availability zone")
            if str(v.get("engine_version", "")).split(".")[0] in ("11", "12") and v.get("engine") == "postgres":
                out.append(f"{r.address}: PostgreSQL {v['engine_version']} is past community end of life; plan the upgrade")
    return out


def build(doc: dict, live: dict, adopt: bool = False) -> dict:
    if not isinstance(live, dict) or any(not isinstance(v, dict) for v in live.values()):
        raise BadInput("running state must be a map of logical id to attributes")
    params = doc.get("Parameters") if isinstance(doc.get("Parameters"), dict) else {}
    resources: list[Resource] = []
    unsupported = []
    seen: set[str] = set()
    for logical_id, body in doc["Resources"].items():
        logical_id = str(logical_id)
        cfn_type = body["Type"]
        kind: Kind | None = KINDS.get(cfn_type)
        if kind is None:
            unsupported.append({"logical_id": logical_id, "cfn_type": cfn_type,
                                "why": "custom resource: it runs code during stack operations, so a person has to decide what replaces it"
                                if cfn_type.startswith(("Custom::", "AWS::CloudFormation::CustomResource")) else "no mapping yet: stays in CloudFormation"})
            continue
        props = resolve(body.get("Properties", {}), params)
        name = tf_name(logical_id)
        while name in seen:
            name += "_2"
        seen.add(name)
        running = live.get(logical_id)
        resources.append(_one(logical_id, f"{kind.tf_type}.{name}", cfn_type, body, kind.attrs, kind.holds_data, props, running, adopt))
        if cfn_type == "AWS::S3::Bucket" and "VersioningConfiguration" in props:
            sub = None if running is None else {"id": running.get("id", ""), "status": running.get("versioning", "Suspended")}
            r = _one(logical_id, f"aws_s3_bucket_versioning.{name}", cfn_type, body, (VERSIONING,), False, props, sub, adopt)
            r.values["bucket_ref"] = f"aws_s3_bucket.{name}.id"
            resources.append(r)
    count = {a: sum(r.action == a for r in resources) for a in ("import", "update", "replace", "unverified")}
    if not resources:
        state = "unverified"
    elif count["replace"]:
        state = "blocked"
    elif count["update"]:
        state = "changes"
    elif count["unverified"]:
        state = "unverified"
    else:
        state = "ready"
    destroy = count["replace"]
    summary = f"Plan: {len(resources) - count['unverified']} to import, {destroy} to add, {count['update']} to change, {destroy} to destroy."
    if count["unverified"]:
        summary += f" {count['unverified']} not checked (no running state)."
    return {
        "state": state,
        "headline": STATES[state] if resources else "Nothing here can be imported yet.",
        "summary": summary,
        "resources": [asdict(r) for r in resources],
        "unsupported": unsupported,
        "followups": _risk(resources) if state == "ready" else [],
        "adopted": [f"{r.address} {n}" for r in resources for n in r.notes] if adopt else [],
        "hcl": hcl(resources),
        "digest": hashlib.sha256(json.dumps([doc, live, adopt], sort_keys=True, default=str).encode()).hexdigest()[:16],
    }


def _lit(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, int | float):
        return str(v)
    if v is None:
        return "null"
    if isinstance(v, list):
        return "[" + ", ".join(_lit(x) for x in v) + "]"
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{_lit(str(k))} = {_lit(x)}" for k, x in v.items()) + " }"
    return json.dumps(str(v)).replace("${", "$${").replace("%{", "%%{")


def hcl(resources: list[Resource]) -> str:
    out = ["# Terraform 1.5+ import blocks. Run `terraform plan` and expect no changes before applying.", ""]
    for r in resources:
        tf_type, name = r.address.split(".", 1)
        out += ["import {", f"  to = {r.address}", f"  id = {_lit(r.import_id or 'FILL-IN-PHYSICAL-ID')}", "}", "", f'resource "{tf_type}" "{name}" {{']
        for key, value in r.values.items():
            if key == "bucket_ref":
                out.append(f"  bucket = {value}")
            elif key == "status":
                out += ["  versioning_configuration {", f"    status = {_lit(value)}", "  }"]
            elif key == "ingress" and isinstance(value, list):
                for rule in value:
                    out.append("  ingress {")
                    out += [f"    {k} = {_lit(rule[k])}" for k in ("protocol", "from_port", "to_port", "cidr_blocks") if k in rule]
                    out.append("  }")
            else:
                out.append(f"  {key} = {_lit(value)}")
        kind = KINDS.get(r.cfn_type)
        if kind and tf_type == kind.tf_type:
            if tf_type == "aws_db_instance":
                out.append("  skip_final_snapshot = false")
            out += list(kind.extra)
        out += ["}", ""]
    return "\n".join(out)
