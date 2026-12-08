"""Synthetic cloud account for a multi-region real-time media platform that hosts customer-deployed voice agents.

A module version generates the desired Terraform-style state; out-of-band console edits make the actual state.
All names, ranges and counts are invented. Documentation address ranges stand in for public addresses."""

from __future__ import annotations

import copy

State = dict[str, dict]

TENANTS = ("t-orchard", "t-harbor")
REGION = {"t-orchard": "us-east-1", "t-harbor": "eu-west-1"}
VPC_CIDR = "10.20.0.0/16"
CORP_CIDR = "198.51.100.0/24"
OLD_MODULE = "1.3.0"
FIXED_MODULE = "1.6.0"
CLUSTERS = {"media_us": "us-east-1", "media_eu": "eu-west-1"}


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def _r(s: State, type_: str, name: str, **attrs) -> None:
    s[f"{type_}.{name}"] = {"type": type_, "name": name, **attrs}


def slug(tenant: str) -> str:
    return tenant.replace("-", "_")


def bucket_id(tenant: str) -> str:
    return f"aws_s3_bucket.recordings_{slug(tenant)}"


def build(version: str = OLD_MODULE, tenants: tuple[str, ...] = TENANTS) -> State:
    """Module 1.3.0 is what the account was built with; 1.6.0 fixes its six defects."""
    new = vtuple(version) >= (1, 6, 0)
    tags = {"owner": "platform-security", "managed_by": "terraform"}
    s: State = {}
    _r(s, "aws_kms_key", "media", rotation=new, purpose="customer-media", region="global", tags=tags)
    _r(s, "aws_kms_key", "logs", rotation=True, purpose="logs", region="global", tags=tags)
    for t in tenants:
        region = REGION.get(t, "us-east-1")
        hygiene = new or t != "t-harbor"
        _r(s, "aws_s3_bucket", f"recordings_{slug(t)}", data_class="customer-media", tenant=t, region=region, encryption="kms", kms_key="aws_kms_key.media", versioning=hygiene,
           access_logging=hygiene, public_access_block=True, readers=[f"{t}-recorder"], tags=tags)
        _r(s, "aws_iam_role", f"{slug(t)}_recorder", tenant=t, region="global", break_glass=False, mfa_required=False, env="prod",
           statements=[{"effect": "Allow", "actions": ["s3:GetObject", "s3:PutObject"], "resources": [bucket_id(t)], "tenant_tag_condition": False}], tags=tags)
    _r(s, "aws_s3_bucket", "sdk_docs_site", data_class="public-docs", tenant=None, region="us-east-1", encryption="aes256", kms_key=None, versioning=True, access_logging=True,
       public_access_block=False, approved_public=True, readers=["public"], tags=tags)
    _r(s, "aws_s3_bucket", "access_logs", data_class="logs", tenant=None, region="us-east-1", encryption="aes256", kms_key=None, versioning=False, access_logging=False,
       public_access_block=True, readers=["security-ops"], tags=tags)
    _r(s, "aws_db_instance", "sessions", data_class="customer-data", region="us-east-1", encrypted=True, kms_key="aws_kms_key.media", publicly_accessible=False, backup_days=14,
       security_group="aws_security_group.sessions_db", tags=tags)
    _r(s, "aws_security_group", "edge", region="us-east-1", ingress=[{"cidr": "0.0.0.0/0", "port": 443}, {"cidr": "0.0.0.0/0", "port": 3478}], public_ok=True, tags=tags)
    _r(s, "aws_security_group", "media_udp", region="us-east-1", ingress=[{"cidr": "0.0.0.0/0", "port": 50000}, {"cidr": "0.0.0.0/0", "port": 7881}], public_ok=True, tags=tags)
    _r(s, "aws_security_group", "sessions_db", region="us-east-1", ingress=[{"cidr": VPC_CIDR, "port": 5432}], public_ok=False, tags=tags)
    _r(s, "aws_security_group", "bastion", region="us-east-1", ingress=[{"cidr": CORP_CIDR, "port": 22}], public_ok=False, tags=tags)
    _r(s, "aws_cloudtrail", "main", region="global", multi_region=True, log_validation=True, kms_key="aws_kms_key.logs", tags=tags)
    for name, region in CLUSTERS.items():
        _r(s, "aws_eks_cluster", name, region=region, public_endpoint_cidrs=[CORP_CIDR], secrets_kms="aws_kms_key.media", audit_logs=new or name == "media_us", tags=tags)
    _r(s, "aws_iam_role", "break_glass", tenant=None, region="global", break_glass=True, mfa_required=True, env="prod",
       statements=[{"effect": "Allow", "actions": ["*"], "resources": ["*"], "tenant_tag_condition": False}], tags=tags)
    _r(s, "aws_iam_role", "staging_deployer", tenant=None, region="global", break_glass=False, mfa_required=False, env="staging",
       statements=[{"effect": "Allow", "actions": ["s3:GetObject"], "resources": ["aws_s3_bucket.sdk_docs_site"], "tenant_tag_condition": False}], tags=tags)
    _r(s, "aws_iam_role", "agent_runtime", tenant=None, region="global", break_glass=False, mfa_required=False, env="prod",
       statements=[{"effect": "Allow", "actions": ["s3:GetObject"], "resources": [bucket_id(t) for t in tenants], "tenant_tag_condition": True}], tags=tags)
    _r(s, "aws_secretsmanager_secret", "llm_provider_key", region="global", rotation_days=90 if new else 0, kms_key="aws_kms_key.media", plaintext_in_env=False, tenants_served=len(tenants), tags=tags)
    _r(s, "aws_cloudwatch_log_group", "agent_transcripts", region="us-east-1", contains="transcripts", retention_days=30 if new else 0, kms_key="aws_kms_key.logs" if new else None, redaction=new, tags=tags)
    _r(s, "kubernetes_deployment", "agent_worker", region="us-east-1", role="aws_iam_role.agent_runtime", secret="aws_secretsmanager_secret.llm_provider_key", ingests="caller-speech",
       guardrail="block" if new else "off", tools=["get_call_summary", "get_order_status", "get_recording_status"], log_group="aws_cloudwatch_log_group.agent_transcripts", provider_zero_retention=True, tags=tags)
    return s


def drifted(desired: State) -> State:
    """Console edits made during incidents: four that matter and two that do not."""
    a = copy.deepcopy(desired)
    a["aws_security_group.sessions_db"]["ingress"].append({"cidr": "0.0.0.0/0", "port": 5432})
    a["aws_s3_bucket.recordings_t_orchard"]["public_access_block"] = False
    a["aws_iam_role.agent_runtime"]["statements"][0]["tenant_tag_condition"] = False
    a["aws_eks_cluster.media_us"]["public_endpoint_cidrs"] = ["0.0.0.0/0"]
    a["aws_db_instance.sessions"]["backup_days"] = 21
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
