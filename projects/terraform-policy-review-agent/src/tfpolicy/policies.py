"""Policy-as-code rules, deterministic fixes, blast radius and generated tests.

Each rule is data plus two small functions: `check` returns the facts of a violation
(or None) and `fix` returns the corrected `after` block. The model never decides a
verdict; it only phrases facts computed here.
"""

from __future__ import annotations

import contextlib
import copy
import json
from collections.abc import Callable
from dataclasses import dataclass

from .plan import Plan, Resource

MAX_BLAST = 3
SEVERITY_WEIGHT = {"critical": 90, "high": 70, "medium": 40}
ADMIN_PORTS = (22, 3389)
WORLD = ("0.0.0.0/0", "::/0")
INTERNAL_CIDR = "10.0.0.0/8"
FORCE_NEW = {("aws_db_instance", "storage_encrypted")}
PAB_KEYS = ("block_public_acls", "block_public_policy", "ignore_public_acls",
            "restrict_public_buckets")


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    severity: str
    domain: str
    resource_type: str
    check: Callable[[Resource], dict | None]
    fix: Callable[[dict, dict], dict]
    meaning: str = ""


def _s3_check(res: Resource):
    off = [k for k in PAB_KEYS if res.after.get(k) is not True]
    return {"disabled": off} if off else None


def _s3_fix(after, facts):
    return {**after, **dict.fromkeys(PAB_KEYS, True)}


def _policy_doc(after: dict) -> dict:
    raw = after.get("policy")
    try:
        doc = json.loads(raw) if isinstance(raw, str) else raw
    except json.JSONDecodeError:
        return {}
    return doc if isinstance(doc, dict) else {}


def _as_list(value) -> list:
    return value if isinstance(value, list) else [value]


def _wild(value) -> bool:
    return "*" in _as_list(value)


def _iam_check(res: Resource):
    stmts = _as_list(_policy_doc(res.after).get("Statement", []))
    for idx, st in enumerate(stmts):
        if (isinstance(st, dict) and st.get("Effect") == "Allow"
                and _wild(st.get("Action")) and _wild(st.get("Resource"))):
            return {"statement": idx}
    return None


def _iam_fix(after, facts):
    doc = _policy_doc(after)
    stmts = _as_list(doc.get("Statement", []))
    stmts[facts["statement"]] = {**stmts[facts["statement"]],
                                 "Action": ["s3:GetObject", "s3:PutObject"],
                                 "Resource": ["arn:aws:s3:::claims-exports/*"]}
    return {**after, "policy": json.dumps({**doc, "Statement": stmts}, sort_keys=True)}


def _admin_rules(rule: dict) -> list[int]:
    lo, hi = rule.get("from_port", 0), rule.get("to_port", 0)
    return [p for p in ADMIN_PORTS if isinstance(lo, int) and isinstance(hi, int) and lo <= p <= hi]


def _open_ingress(after: dict):
    for idx, rule in enumerate(after.get("ingress") or []):
        cidrs = (rule.get("cidr_blocks") or []) + (rule.get("ipv6_cidr_blocks") or [])
        ports = _admin_rules(rule)
        if ports and any(c in WORLD for c in cidrs):
            return idx, ports[0], next(c for c in cidrs if c in WORLD)
    return None


def _sg_check(res: Resource):
    hit = _open_ingress(res.after)
    return {"rule_index": hit[0], "port": hit[1], "cidr": hit[2]} if hit else None


def _sg_fix(after, facts):
    ingress = copy.deepcopy(after["ingress"])
    rule = ingress[facts["rule_index"]]
    rule["cidr_blocks"] = [INTERNAL_CIDR]
    rule["ipv6_cidr_blocks"] = []
    return {**after, "ingress": ingress}


def _stg_check(res: Resource):
    return {"allow_public": True} if res.after.get("allow_nested_items_to_be_public") is True else None


def _stg_fix(after, facts):
    return {**after, "allow_nested_items_to_be_public": False}


def _rds_check(res: Resource):
    return {"storage_encrypted": res.after.get("storage_encrypted")} \
        if res.after.get("storage_encrypted") is not True else None


def _rds_fix(after, facts):
    return {**after, "storage_encrypted": True}


RULES: dict[str, Rule] = {r.id: r for r in [
    Rule("AWS-S3-001", "S3 bucket public access block is not fully on", "high", "storage",
         "aws_s3_bucket_public_access_block", _s3_check, _s3_fix,
         "Some switches that stop the bucket from being made public are turned off, so its data can become publicly readable."),
    Rule("AWS-IAM-001", "IAM policy allows every action on every resource", "critical", "iam",
         "aws_iam_policy", _iam_check, _iam_fix,
         "The policy grants every permission on every resource, so whoever holds it can do anything in the account."),
    Rule("AWS-NET-001", "Security group opens an admin port to the internet", "high", "networking",
         "aws_security_group", _sg_check, _sg_fix,
         "Remote-administration access (SSH or RDP) is open to anyone on the internet, which invites brute-force attacks."),
    Rule("AZ-STG-001", "Storage account allows public blob access", "high", "storage",
         "azurerm_storage_account", _stg_check, _stg_fix,
         "Anyone on the internet can read blobs that are marked public."),
    Rule("AWS-RDS-001", "Database storage is not encrypted at rest", "high", "data",
         "aws_db_instance", _rds_check, _rds_fix,
         "Database files are stored unencrypted, so a stolen disk or snapshot exposes patient records."),
]}


@dataclass
class Finding:
    id: str
    rule_id: str
    address: str
    severity: str
    domain: str
    title: str
    facts: dict
    priority: int

    def as_dict(self) -> dict:
        return self.__dict__.copy()


def evaluate(plan: Plan) -> list[Finding]:
    out = []
    for res in plan.resources.values():
        if not res.live:
            continue
        for rule in RULES.values():
            if res.type != rule.resource_type:
                continue
            facts = rule.check(res)
            if facts is not None:
                prio = SEVERITY_WEIGHT[rule.severity] + 5 * len(plan.dependents(res.address))
                out.append(Finding(f"{rule.id}:{res.address}", rule.id, res.address,
                                   rule.severity, rule.domain, rule.title, facts, prio))
    return sorted(out, key=lambda f: (-f.priority, f.id))


def _show(value) -> str:
    if isinstance(value, str) and value.startswith("{"):
        with contextlib.suppress(json.JSONDecodeError):
            value = json.loads(value)
    return json.dumps(value, sort_keys=True)


def attr_diff(before: dict, after: dict) -> list[str]:
    lines = []
    for key in sorted(set(before) | set(after)):
        if before.get(key) != after.get(key):
            if key in before:
                lines.append(f"- {key} = {_show(before[key])}")
            lines.append(f"+ {key} = {_show(after[key])}")
    return lines


def blast_radius(plan: Plan, finding: Finding, new_after: dict) -> dict:
    res = plan.resources[finding.address]
    forced = sorted(k for (t, k) in FORCE_NEW
                    if t == res.type and res.after.get(k) != new_after.get(k))
    replaced = bool(forced)
    touched = [res.address] + (plan.dependents(res.address) if replaced else [])
    return {"replaced": replaced, "forced_by": forced, "touched": touched,
            "count": len(touched), "limit": MAX_BLAST, "blocked": len(touched) > MAX_BLAST}


def build_fix(plan: Plan, finding: Finding) -> dict:
    res = plan.resources[finding.address]
    rule = RULES[finding.rule_id]
    new_after = rule.fix(res.after, finding.facts)
    return {"after": new_after, "diff": attr_diff(res.after, new_after),
            "blast": blast_radius(plan, finding, new_after)}


def verify_fix(plan: Plan, finding: Finding, new_after: dict) -> bool:
    """The patched plan must clear this finding and introduce no new one."""
    trial = plan.clone()
    trial.resources[finding.address].after = copy.deepcopy(new_after)
    before = {f.id for f in evaluate(plan)}
    after = {f.id for f in evaluate(trial)}
    return finding.id not in after and after <= before


def generate_test(finding: Finding, new_after: dict) -> str:
    """A `terraform test` file asserting the fixed attribute values."""
    res_type, _, name = finding.address.partition(".")
    asserts = []
    for key, val in new_after.items():
        if key in ("policy", "ingress", "tags"):
            continue
        if finding.rule_id in ("AWS-S3-001",) and key not in PAB_KEYS:
            continue
        if finding.rule_id == "AZ-STG-001" and key != "allow_nested_items_to_be_public":
            continue
        if finding.rule_id == "AWS-RDS-001" and key != "storage_encrypted":
            continue
        asserts.append((key, val))
    if finding.rule_id == "AWS-IAM-001":
        cond = f'!strcontains({finding.address}.policy, "\\"Action\\":\\"*\\"")'
        asserts = [("policy", cond)]
    if finding.rule_id == "AWS-NET-001":
        cond = (f'!contains(flatten([for r in {finding.address}.ingress : r.cidr_blocks]), '
                f'"0.0.0.0/0")')
        asserts = [("ingress", cond)]
    body = []
    for key, val in asserts:
        cond = val if key in ("policy", "ingress") else \
            f"{finding.address}.{key} == {json.dumps(val)}"
        body.append(f'  assert {{\n    condition     = {cond}\n'
                    f'    error_message = "{finding.rule_id}: {finding.address} {key}"\n  }}')
    return (f'run "{finding.rule_id.lower()}_{name}" {{\n  command = plan\n'
            + "\n".join(body) + "\n}\n")


def policy_catalog() -> list[dict]:
    return [{"id": r.id, "title": r.title, "severity": r.severity, "domain": r.domain,
             "resource_type": r.resource_type, "meaning": r.meaning} for r in RULES.values()]
