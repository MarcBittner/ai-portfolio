"""Synthetic AWS account for a K-12 student-insight platform.

A module version generates the desired Terraform-style state; out-of-band console edits make the actual state.
All names, ranges and counts are invented. Documentation address ranges stand in for public addresses."""

from __future__ import annotations

import copy

State = dict[str, dict]

DISTRICTS = ("d-oak", "d-pine")
VPC_CIDR = "10.20.0.0/16"
CORP_CIDR = "198.51.100.0/24"
OLD_MODULE = "1.3.0"
FIXED_MODULE = "1.6.0"


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def _r(s: State, type_: str, name: str, **attrs) -> None:
    s[f"{type_}.{name}"] = {"type": type_, "name": name, **attrs}


def bucket_id(district: str) -> str:
    return f"aws_s3_bucket.records_{district.replace('-', '_')}"


def build(version: str = OLD_MODULE, districts: tuple[str, ...] = DISTRICTS) -> State:
    """Module 1.3.0 is what the account was built with; 1.6.0 fixes its four defects."""
    new = vtuple(version) >= (1, 6, 0)
    tags = {"owner": "platform-security", "managed_by": "terraform"}
    s: State = {}
    _r(s, "aws_kms_key", "students", rotation=new, purpose="student-data", tags=tags)
    _r(s, "aws_kms_key", "logs", rotation=True, purpose="logs", tags=tags)
    for d in districts:
        slug = d.replace("-", "_")
        hygiene = new or d != "d-pine"
        _r(s, "aws_s3_bucket", f"records_{slug}", data_class="student-pii", district=d, encryption="kms", kms_key="aws_kms_key.students",
           versioning=hygiene, access_logging=hygiene, public_access_block=True, readers=[f"{d}-app"], tags=tags)
        _r(s, "aws_iam_role", f"{slug}_app", district=d, break_glass=False, mfa_required=False,
           statements=[{"effect": "Allow", "actions": ["s3:GetObject", "s3:PutObject"], "resources": [bucket_id(d)], "district_tag_condition": False}], tags=tags)
    _r(s, "aws_s3_bucket", "directory_site", data_class="directory", district=None, encryption="aes256", kms_key=None, versioning=True, access_logging=True,
       public_access_block=False, approved_public=True, readers=["public"], tags=tags)
    _r(s, "aws_s3_bucket", "access_logs", data_class="logs", district=None, encryption="aes256", kms_key=None, versioning=False, access_logging=False,
       public_access_block=True, readers=["security-ops"], tags=tags)
    _r(s, "aws_db_instance", "insights", data_class="student-pii", encrypted=True, kms_key="aws_kms_key.students", publicly_accessible=False, backup_days=14, security_group="aws_security_group.insights_db", tags=tags)
    _r(s, "aws_security_group", "alb", ingress=[{"cidr": "0.0.0.0/0", "port": 443}], public_ok=True, tags=tags)
    _r(s, "aws_security_group", "insights_db", ingress=[{"cidr": VPC_CIDR, "port": 5432}], public_ok=False, tags=tags)
    _r(s, "aws_security_group", "bastion", ingress=[{"cidr": CORP_CIDR, "port": 22}], public_ok=False, tags=tags)
    _r(s, "aws_cloudtrail", "main", multi_region=True, log_validation=True, kms_key="aws_kms_key.logs", tags=tags)
    _r(s, "aws_iam_role", "break_glass", district=None, break_glass=True, mfa_required=True,
       statements=[{"effect": "Allow", "actions": ["*"], "resources": ["*"], "district_tag_condition": False}], tags=tags)
    _r(s, "aws_iam_role", "assistant", district=None, break_glass=False, mfa_required=False,
       statements=[{"effect": "Allow", "actions": ["s3:GetObject"], "resources": [bucket_id(d) for d in districts], "district_tag_condition": True}], tags=tags)
    _r(s, "aws_cloudwatch_log_group", "assistant_prompts", contains="prompts", retention_days=30 if new else 0, kms_key="aws_kms_key.logs" if new else None, redaction=new, tags=tags)
    _r(s, "aws_lambda_function", "assistant", role="aws_iam_role.assistant", ingests="student-authored-text", guardrail="block" if new else "off",
       tools=["get_attendance", "get_assignments", "get_flags"], log_group="aws_cloudwatch_log_group.assistant_prompts", provider_zero_retention=True, tags=tags)
    return s


def drifted(desired: State) -> State:
    """Console edits made during incidents: three that matter and two that do not."""
    a = copy.deepcopy(desired)
    a["aws_security_group.insights_db"]["ingress"].append({"cidr": "0.0.0.0/0", "port": 5432})
    a["aws_s3_bucket.records_d_oak"]["public_access_block"] = False
    a["aws_iam_role.assistant"]["statements"][0]["district_tag_condition"] = False
    a["aws_db_instance.insights"]["backup_days"] = 21
    a["aws_s3_bucket.access_logs"]["tags"] = {**a["aws_s3_bucket.access_logs"]["tags"], "owner": "security-ops"}
    return a


def account() -> tuple[State, State]:
    d = build(OLD_MODULE)
    return d, drifted(d)


def drift(desired: State, actual: State) -> list[dict]:
    out = []
    for rid in sorted(set(desired) | set(actual)):
        d, a = desired.get(rid), actual.get(rid)
        if d is None:
            out.append({"resource": rid, "change": "added outside IaC", "attrs": []})
        elif a is None:
            out.append({"resource": rid, "change": "missing from actual", "attrs": []})
        elif d != a:
            out.append({"resource": rid, "change": "changed", "attrs": sorted(k for k in set(d) | set(a) if d.get(k) != a.get(k))})
    return out


def count_by_type(s: State) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in s.values():
        out[r["type"]] = out.get(r["type"], 0) + 1
    return dict(sorted(out.items()))
