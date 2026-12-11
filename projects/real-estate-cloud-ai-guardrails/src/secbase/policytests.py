"""Policy tests: every rule has a state that must trip it and states that must not (decoys), plus a clean module output that must be silent."""

from __future__ import annotations

from . import remediate, rules
from .site import PIPELINE_CELLS, build

SG = "security_group"


def _sg(name: str, tier: str, src: list[str], ports: list[int], **extra) -> dict:
    return {"op": "add", "id": f"{SG}.{name}", "resource": {"type": SG, "name": name, "tier": tier, "src": src, "ports": ports, "hosts": 5, "tags": {"owner": "test"}, **extra}}


def _set(rid: str, path: str, value) -> dict:
    return {"op": "set", "id": rid, "path": path, "value": value}


ALL = "*"
CASES = [
    ("net-exposure", "SSH allowed from the whole internet on an admin group", [_sg("t", "admin", ["0.0.0.0/0"], [22])], "security_group.t"),
    ("net-exposure", "database port open to the world on the app tier", [_sg("t", "app", ["0.0.0.0/0"], [5432])], "security_group.t"),
    ("net-exposure", "admin group allows an office range outside the VPN", [_sg("t", "admin", ["198.51.100.0/24"], [22])], "security_group.t"),
    ("rds-exposure", "resident database publicly accessible", [_set("rds_instance.analytics_db", "publicly_accessible", True)], "rds_instance.analytics_db"),
    ("rds-exposure", "resident database not encrypted", [_set("rds_instance.analytics_db", "encrypted", False)], "rds_instance.analytics_db"),
    ("tenant-scope", "property role reads the shared bucket without a prefix", [_set("iam_role.app_property_reader", "statements", [{"actions": ["s3:GetObject"], "resource": "s3_bucket.resident_records", "scope": "bucket"}])], "iam_role.app_property_reader"),
    ("iam-wildcard", "pipeline role with s3:* on every resource", [_set("iam_role.property_etl", "statements", [{"actions": ["s3:*"], "resource": ALL, "scope": "bucket"}])], "iam_role.property_etl"),
    ("iam-wildcard", "pipeline role that can pass any role", [_set("iam_role.property_etl", "statements", [{"actions": ["iam:PassRole"], "resource": ALL, "scope": "bucket"}])], "iam_role.property_etl"),
    ("s3-resident-data", "resident bucket on provider encryption", [_set("s3_bucket.property_exports", "encryption", "sse-s3")], "s3_bucket.property_exports"),
    ("s3-resident-data", "resident bucket without a TLS-only policy", [_set("s3_bucket.resident_records", "tls_only", False)], "s3_bucket.resident_records"),
    ("llm-resident-data", "assistant sends resident identifiers to the model", [_set("llm_app.insights_assistant", "pii_redaction", False)], "llm_app.insights_assistant"),
    ("llm-resident-data", "assistant retrieves across properties", [_set("llm_app.insights_assistant", "retrieval_tenant_filter", False)], "llm_app.insights_assistant"),
    ("trail-coverage", "data events for the resident buckets removed", [_set("cloudtrail.org_trail", "data_events", [])], "cloudtrail.org_trail"),
    ("net-exposure", "decoy: the load balancer on 443 is an approved public service", [_sg("t", "public", ["0.0.0.0/0"], [443], public_ok=True)], None),
    ("iam-wildcard", "decoy: the MFA-gated break-glass role keeps its wildcard", [], None),
    ("s3-resident-data", "decoy: build-log bucket without versioning or a key", [_set("s3_bucket.build_logs", "versioning", False)], None),
    ("s3-resident-data", "decoy: public assets bucket without a public access block", [_set("s3_bucket.public_assets", "public_access_block", False)], None),
    ("rds-exposure", "decoy: public synthetic sandbox database", [_set("rds_instance.sandbox_db", "publicly_accessible", True)], None),
    ("llm-resident-data", "decoy: help-center bot with no resident data and no controls", [_set("llm_app.help_center_bot", "pii_redaction", False)], None),
]


def run() -> dict:
    clean = build("staging-b", "2.4.0", PIPELINE_CELLS)
    out = []
    got_clean = rules.evaluate(clean)
    out.append({"rule": "all", "name": "unmodified module output has no findings", "expect": None, "got": [f["resource"] for f in got_clean], "ok": not got_clean})
    for rule, name, ops, expect in CASES:
        got = [f["resource"] for f in rules.RULES[rule].check(remediate.apply(clean, ops))]
        out.append({"rule": rule, "name": name, "expect": expect, "got": got, "ok": got == ([expect] if expect else [])})
    passed = sum(c["ok"] for c in out)
    return {"total": len(out), "passed": passed, "failed": len(out) - passed, "cases": out}
