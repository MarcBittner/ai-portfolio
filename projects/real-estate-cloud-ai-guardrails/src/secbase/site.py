"""Synthetic AWS estate: a module version generates the desired Terraform-style state; out-of-band edits make the deployed state.

All names, ranges and counts are invented. Documentation address ranges are used for public addresses."""

from __future__ import annotations

import copy

State = dict[str, dict]

VPN_CIDR = "10.250.0.0/24"
APP_CIDR = "10.0.0.0/16"
PIPELINE_CELLS = (("cell-c", 40), ("cell-d", 60))
PROD_CELLS = (("cell-a", 1200), ("cell-b", 800))
STUDENT_BUCKETS = ("s3_bucket.resident_records", "s3_bucket.property_exports")
SERVICE_NAMES = ("property-etl", "reporting", "ai-assistant")


def vtuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in v.split("."))


def _r(state: State, type_: str, name: str, **attrs) -> None:
    state[f"{type_}.{name}"] = {"type": type_, "name": name, **attrs}


def build(env: str = "prod-us", version: str = "2.1.0", cells: tuple | None = None) -> State:
    """cells: (name, properties). Module 2.1.0 defaults property exports to provider encryption, bucket-wide tenant reads, an unguarded assistant and a trail without data events."""
    new = vtuple(version) >= (2, 4, 0)
    cells = cells or PROD_CELLS
    admin_src = "0.0.0.0/0" if version == "2.5.0" else VPN_CIDR
    s: State = {}
    tags = {"env": env, "owner": "platform-security"}
    data_tags = {"env": env, "owner": "data-platform"}
    ai_tags = {"env": env, "owner": "ai-product"}
    _r(s, "security_group", "alb_https", tier="public", src=["0.0.0.0/0"], ports=[443], public_ok=True, hosts=6, tags=tags)
    _r(s, "security_group", "bastion_vpn", tier="admin", src=[admin_src], ports=[22], hosts=12, tags=tags)
    _r(s, "security_group", "app_internal", tier="app", src=[APP_CIDR], ports=[8080], hosts=40, tags=tags)
    _r(s, "kms_key", "resident_data", rotation=True, tags=tags)
    for bucket, strict in (("resident_records", True), ("property_exports", new)):
        _r(s, "s3_bucket", bucket, klass="resident-data", multi_tenant=bucket == "resident_records", encryption="cmk" if strict else "sse-s3", kms_key="kms_key.resident_data" if strict else None,
           versioning=strict, public_access_block=True, tls_only=strict, access_logging=strict, tags=data_tags)
    _r(s, "s3_bucket", "build_logs", klass="logs", multi_tenant=False, encryption="sse-s3", kms_key=None, versioning=False, public_access_block=True, tls_only=True, access_logging=False, tags=tags)
    _r(s, "s3_bucket", "public_assets", klass="public-assets", multi_tenant=False, encryption="sse-s3", kms_key=None, versioning=False, public_access_block=False, tls_only=False, access_logging=False, tags=tags)
    _r(s, "iam_role", "app_property_reader", klass="tenant-app", mfa_required=False, trust=["service/ecs-tasks"], boundary=None,
       statements=[{"actions": ["s3:GetObject"], "resource": "s3_bucket.resident_records", "scope": "prefix" if new else "bucket"}], tags=ai_tags)
    _r(s, "iam_role", "property_etl", klass="pipeline", mfa_required=False, trust=["service/ecs-tasks"], boundary=None,
       statements=[{"actions": ["s3:GetObject", "s3:PutObject"], "resource": "s3_bucket.property_exports", "scope": "bucket"}, {"actions": ["rds-db:connect"], "resource": "rds_instance.analytics_db", "scope": "bucket"}], tags=data_tags)
    _r(s, "iam_role", "break_glass_admin", klass="break-glass", mfa_required=True, trust=["role/security-oncall"], boundary=None, statements=[{"actions": ["*"], "resource": "*", "scope": "bucket"}], tags=tags)
    _r(s, "rds_instance", "analytics_db", data_class="resident", encrypted=True, publicly_accessible=False, backup_days=14, tags=data_tags)
    _r(s, "rds_instance", "sandbox_db", data_class="synthetic", encrypted=True, publicly_accessible=True, backup_days=1, tags=data_tags)
    _r(s, "llm_app", "insights_assistant", data_class="resident", model="bedrock-hosted model", pii_redaction=new, output_guardrail=new, retrieval_tenant_filter=new, properties=800, tags=ai_tags)
    _r(s, "llm_app", "help_center_bot", data_class="public", model="bedrock-hosted model", pii_redaction=False, output_guardrail=False, retrieval_tenant_filter=False, properties=2000, tags=ai_tags)
    _r(s, "cloudtrail", "org_trail", multi_region=True, log_validation=new, data_events=list(STUDENT_BUCKETS) if new else [], tags=tags)
    _r(s, "ecs_service", "app", desired_count=4, tags=tags)
    for name, properties in cells:
        _r(s, "app_cell", name.replace("-", "_"), properties=properties, tags=tags)
    return s


def drifted(desired: State) -> State:
    """Out-of-band edits on prod-us: three that matter and two that do not."""
    a = copy.deepcopy(desired)
    _r(a, "security_group", "bastion_ssh_temp", tier="admin", src=["0.0.0.0/0"], ports=[22], hosts=12, tags={"env": "prod-us", "owner": "platform-security", "note": "temporary, outage debugging"})
    a["iam_role.property_etl"]["statements"] = [{"actions": ["s3:*"], "resource": "*", "scope": "bucket"}]
    a["rds_instance.analytics_db"]["publicly_accessible"] = True
    a["s3_bucket.build_logs"]["tags"] = {**a["s3_bucket.build_logs"]["tags"], "owner": "data-platform"}
    a["ecs_service.app"]["desired_count"] = 6
    return a


def prod_us() -> tuple[State, State]:
    d = build("prod-us", "2.1.0")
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


def total_properties(s: State) -> int:
    return sum(r["properties"] for r in s.values() if r["type"] == "app_cell")


def count_by_type(s: State) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in s.values():
        out[r["type"]] = out.get(r["type"], 0) + 1
    return dict(sorted(out.items()))
