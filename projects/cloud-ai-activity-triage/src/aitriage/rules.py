"""Detections as code: each rule carries its ATT&CK technique, its weight, its containment and its own tests."""

from aitriage.events import AI_IDENTITIES, KNOWN_NETS, _e


def principal(e: dict) -> str:
    return e["userIdentity"]["principal"]


def _unapproved_secret(e):
    p = AI_IDENTITIES.get(principal(e))
    return bool(p) and e["eventName"] == "GetSecretValue" and e["requestParameters"].get("secretId") not in p["secrets"]


def _ai_creates_credential(e):
    return principal(e) in AI_IDENTITIES and e["eventName"] in ("CreateAccessKey", "AttachRolePolicy", "PutRolePolicy")


def _ai_touches_logging(e):
    return principal(e) in AI_IDENTITIES and e["eventName"] in ("StopLogging", "DeleteTrail", "PutEventSelectors")


def _key_unknown_network(e):
    return AI_IDENTITIES.get(principal(e), {}).get("kind") == "Model API key" and not e["sourceIPAddress"].startswith(KNOWN_NETS)


def _bulk_read(e):
    return principal(e) in AI_IDENTITIES and e["eventName"] == "GetObject" and e["requestParameters"].get("megabytes", 0) > 0


def _t(who, source, name, ip="10.0.0.1", **params):
    return _e(0, "00:00:00", who, source, name, ip, **params)


RULES = [
    {"id": "AI-001", "name": "AI identity asks for a secret it was never granted", "technique": "T1555.006", "tactic": "Credential Access",
     "weight": 40, "match": _unapproved_secret, "logic": "principal is an AI identity AND eventName = GetSecretValue AND secretId not in its approved list",
     "contain": "Revoke the role's active sessions and rotate the secret",
     "fires": [_t("role/support-agent", "secretsmanager", "GetSecretValue", secretId="prod/payments-db")],
     "quiet": [_t("role/support-agent", "secretsmanager", "GetSecretValue", secretId="support/zendesk-token")]},
    {"id": "AI-002", "name": "AI identity creates or widens credentials", "technique": "T1098.001", "tactic": "Persistence",
     "weight": 45, "match": _ai_creates_credential, "logic": "principal is an AI identity AND eventName in (CreateAccessKey, AttachRolePolicy, PutRolePolicy)",
     "contain": "Deactivate the new access key and attach a deny-IAM policy to the role",
     "fires": [_t("role/support-agent", "iam", "CreateAccessKey")],
     "quiet": [_t("role/terraform-deploy", "iam", "CreateAccessKey")]},
    {"id": "AI-003", "name": "AI identity tries to change audit logging", "technique": "T1562.008", "tactic": "Defense Evasion",
     "weight": 40, "match": _ai_touches_logging, "logic": "principal is an AI identity AND eventName in (StopLogging, DeleteTrail, PutEventSelectors); denied attempts count",
     "contain": "Revoke the role's active sessions and confirm the trail is still logging",
     "fires": [_t("role/support-agent", "cloudtrail", "StopLogging")],
     "quiet": [_t("role/support-agent", "cloudtrail", "DescribeTrails")]},
    {"id": "AI-004", "name": "Model API key used from an unknown network", "technique": "T1078.004", "tactic": "Initial Access",
     "weight": 70, "threshold": 3, "match": _key_unknown_network, "logic": "principal is a model API key AND sourceIPAddress outside company ranges, 3 or more calls",
     "contain": "Deactivate the access key and issue a new one to the owning team",
     "fires": [_t("user/llm-batch-key", "bedrock", "InvokeModel", "203.0.113.5")] * 3,
     "quiet": [_t("user/llm-batch-key", "bedrock", "InvokeModel", "198.51.100.9")] * 3},
    {"id": "AI-005", "name": "AI identity reads over 1 GB of objects", "technique": "T1530", "tactic": "Collection",
     "weight": 55, "sum": ("megabytes", 1024), "match": _bulk_read, "logic": "principal is an AI identity AND GetObject, sum of megabytes over 1024 in the day",
     "contain": "Suspend the integration's S3 access until the owner confirms the job",
     "fires": [_t("role/mcp-warehouse-connector", "s3", "GetObject", megabytes=600)] * 2,
     "quiet": [_t("role/nightly-backup", "s3", "GetObject", megabytes=600)] * 2},
]


def evaluate_rule(rule: dict, events: list[dict]) -> dict[str, list[dict]]:
    """Principal -> matching events, only where the rule's threshold is met."""
    hits: dict[str, list[dict]] = {}
    for e in events:
        if rule["match"](e):
            hits.setdefault(principal(e), []).append(e)
    if "sum" in rule:
        field, limit = rule["sum"]
        return {p: h for p, h in hits.items() if sum(e["requestParameters"].get(field, 0) for e in h) > limit}
    return {p: h for p, h in hits.items() if len(h) >= rule.get("threshold", 1)}


def self_test(rule: dict) -> dict:
    return {"fires": bool(evaluate_rule(rule, rule["fires"])), "quiet": not evaluate_rule(rule, rule["quiet"])}
