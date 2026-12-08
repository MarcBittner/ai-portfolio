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


def _bk(name: str, **kw):
    return _m(lambda s: s[name].update(**kw))


CASES: list[tuple[str, Callable[[State], State], set[str]]] = [
    ("clean module output", _m(lambda s: None), set()),
    ("public docs site is approved", _bk("aws_s3_bucket.sdk_docs_site", public_access_block=False), set()),
    ("log bucket with provider key and no versioning", _bk("aws_s3_bucket.access_logs", versioning=False, encryption="aes256"), set()),
    ("edge group also open on 80 via media range", _m(lambda s: s["aws_security_group.media_udp"]["ingress"].append({"cidr": "0.0.0.0/0", "port": 3478})), set()),
    ("break-glass role keeps a wildcard behind MFA", _bk("aws_iam_role.break_glass", mfa_required=True), set()),
    ("longer database backups", _bk("aws_db_instance.sessions", backup_days=35), set()),
    ("staging role may also write the docs bucket", _m(lambda s: s["aws_iam_role.staging_deployer"]["statements"][0]["actions"].append("s3:PutObject")), set()),
    ("break-glass role without MFA", _bk("aws_iam_role.break_glass", mfa_required=False), {"iam-wildcard"}),
    ("media group open on SSH", _m(lambda s: s["aws_security_group.media_udp"]["ingress"].append({"cidr": "0.0.0.0/0", "port": 22})), {"sg-open-ingress"}),
    ("recording bucket with provider key", _bk("aws_s3_bucket.recordings_t_orchard", encryption="aes256"), {"s3-recording-encryption"}),
    ("recording bucket public", _bk("aws_s3_bucket.recordings_t_harbor", public_access_block=False), {"s3-public-exposure"}),
    ("recording bucket without logging", _bk("aws_s3_bucket.recordings_t_harbor", access_logging=False), {"s3-hygiene"}),
    ("session database public", _bk("aws_db_instance.sessions", publicly_accessible=True), {"db-session-data"}),
    ("trail single region", _bk("aws_cloudtrail.main", multi_region=False), {"cloudtrail-coverage"}),
    ("transcripts kept 90 days", _bk("aws_cloudwatch_log_group.agent_transcripts", retention_days=90), {"agent-transcript-logs"}),
    ("guardrail detect only", _bk("kubernetes_deployment.agent_worker", guardrail="detect"), {"agent-injection-guard"}),
    ("agent role without tenant condition", _m(lambda s: s["aws_iam_role.agent_runtime"]["statements"][0].update(tenant_tag_condition=False)), {"iam-cross-tenant"}),
    ("staging role reaches the production cluster", _m(lambda s: s["aws_iam_role.staging_deployer"]["statements"][0]["resources"].append("aws_eks_cluster.media_us")), {"iam-env-separation"}),
    ("API server open to the world", _bk("aws_eks_cluster.media_us", public_endpoint_cidrs=["0.0.0.0/0"]), {"k8s-hardening"}),
    ("cluster without secrets encryption", _bk("aws_eks_cluster.media_eu", secrets_kms=None), {"k8s-hardening"}),
    ("provider key never rotated", _bk("aws_secretsmanager_secret.llm_provider_key", rotation_days=0), {"provider-secret"}),
    ("provider key copied into a plain variable", _bk("aws_secretsmanager_secret.llm_provider_key", plaintext_in_env=True), {"provider-secret"}),
    ("key rotation off", _bk("aws_kms_key.logs", rotation=False), {"kms-rotation"}),
]


def run() -> dict:
    base = build(FIXED_MODULE)
    rows = []
    for name, mutate, expected in CASES:
        got = {f["rule"] for f in evaluate(mutate(base))}
        rows.append({"case": name, "expected": sorted(expected), "got": sorted(got), "ok": got == expected})
    old = {f["rule"] for f in evaluate(build(OLD_MODULE))}
    want = {"kms-rotation", "agent-injection-guard", "agent-transcript-logs", "s3-hygiene", "provider-secret", "k8s-hardening"}
    rows.append({"case": "old module output has its six defects", "expected": sorted(want), "got": sorted(old), "ok": old == want})
    passed = sum(r["ok"] for r in rows)
    return {"cases": rows, "passed": passed, "failed": len(rows) - passed, "total": len(rows)}
