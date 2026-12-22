from datetime import date, timedelta

from .spec import Spec

FIX_DAYS = {"high": 5, "medium": 15}

CONTROLS = [
    ("SEC-01", "high", "Streams are encrypted with a customer KMS key",
     lambda s: s.stream_kms, {"stream_kms": True}),
    ("SEC-02", "high", "Consumer IAM role reads one stream, nothing else",
     lambda s: s.consumer_iam == "scoped", {"consumer_iam": "scoped"}),
    ("SEC-03", "medium", "AWS services are reached over private endpoints",
     lambda s: s.private_endpoints, {"private_endpoints": True}),
    ("SEC-04", "medium", "Job clusters are bound to a cluster policy",
     lambda s: s.cluster_policy, {"cluster_policy": True}),
    ("SEC-05", "high", "Operator names are masked in Unity Catalog",
     lambda s: s.pii_mask, {"pii_mask": True}),
    ("SEC-06", "high", "Bedrock assistant has a guardrail attached",
     lambda s: s.guardrail, {"guardrail": True}),
    ("SEC-07", "medium", "Knowledge base returns only documents the caller may read",
     lambda s: s.knowledge_base_scoped, {"knowledge_base_scoped": True}),
]


def findings(s: Spec, today: date) -> list[dict]:
    return [
        {
            "id": cid,
            "severity": sev,
            "control": text,
            "due": (today + timedelta(days=FIX_DAYS[sev])).isoformat(),
            "fix": fix,
        }
        for cid, sev, text, ok, fix in CONTROLS
        if not ok(s)
    ]
