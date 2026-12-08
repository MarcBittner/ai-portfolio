"""Fixture suite for the rules: minimal changes to the clean module output must fire exactly the named rule, and look-alikes must stay silent."""

from __future__ import annotations

import copy
from collections.abc import Callable

from .aws import FIXED_MODULE, OLD_MODULE, State, build
from .rules import evaluate


def _m(fn: Callable[[State], None]) -> Callable[[State], State]:
    def go(s: State) -> State:
        s = copy.deepcopy(s)
        fn(s)
        return s
    return go


CASES: list[tuple[str, Callable[[State], State], set[str]]] = [
    ("clean module output", _m(lambda s: None), set()),
    ("public directory site is approved", _m(lambda s: s["aws_s3_bucket.directory_site"].update(public_access_block=False)), set()),
    ("log bucket with provider key and no versioning", _m(lambda s: s["aws_s3_bucket.access_logs"].update(versioning=False, encryption="aes256")), set()),
    ("load balancer open on 443 and 80", _m(lambda s: s["aws_security_group.alb"]["ingress"].append({"cidr": "0.0.0.0/0", "port": 80})), set()),
    ("break-glass role keeps a wildcard behind MFA", _m(lambda s: s["aws_iam_role.break_glass"].update(mfa_required=True)), set()),
    ("longer database backups", _m(lambda s: s["aws_db_instance.insights"].update(backup_days=35)), set()),
    ("break-glass role without MFA", _m(lambda s: s["aws_iam_role.break_glass"].update(mfa_required=False)), {"iam-wildcard"}),
    ("load balancer open on 22", _m(lambda s: s["aws_security_group.alb"]["ingress"].append({"cidr": "0.0.0.0/0", "port": 22})), {"sg-open-ingress"}),
    ("student bucket with provider key", _m(lambda s: s["aws_s3_bucket.records_d_oak"].update(encryption="aes256")), {"s3-student-encryption"}),
    ("student bucket public", _m(lambda s: s["aws_s3_bucket.records_d_pine"].update(public_access_block=False)), {"s3-public-exposure"}),
    ("student bucket without logging", _m(lambda s: s["aws_s3_bucket.records_d_pine"].update(access_logging=False)), {"s3-hygiene"}),
    ("database public", _m(lambda s: s["aws_db_instance.insights"].update(publicly_accessible=True)), {"rds-student-data"}),
    ("trail single region", _m(lambda s: s["aws_cloudtrail.main"].update(multi_region=False)), {"cloudtrail-coverage"}),
    ("prompt logs kept 90 days", _m(lambda s: s["aws_cloudwatch_log_group.assistant_prompts"].update(retention_days=90)), {"llm-prompt-logs"}),
    ("guardrail detect only", _m(lambda s: s["aws_lambda_function.assistant"].update(guardrail="detect")), {"llm-injection-guard"}),
    ("assistant without district condition", _m(lambda s: s["aws_iam_role.assistant"]["statements"][0].update(district_tag_condition=False)), {"iam-cross-district"}),
    ("key rotation off", _m(lambda s: s["aws_kms_key.logs"].update(rotation=False)), {"kms-rotation"}),
]


def run() -> dict:
    base = build(FIXED_MODULE)
    rows = []
    for name, mutate, expected in CASES:
        got = {f["rule"] for f in evaluate(mutate(base))}
        rows.append({"case": name, "expected": sorted(expected), "got": sorted(got), "ok": got == expected})
    old = {f["rule"] for f in evaluate(build(OLD_MODULE))}
    rows.append({"case": "old module output has its four defects", "expected": ["kms-rotation", "llm-injection-guard", "llm-prompt-logs", "s3-hygiene"], "got": sorted(old), "ok": old == {"kms-rotation", "llm-injection-guard", "llm-prompt-logs", "s3-hygiene"}})
    passed = sum(r["ok"] for r in rows)
    return {"cases": rows, "passed": passed, "failed": len(rows) - passed, "total": len(rows)}
