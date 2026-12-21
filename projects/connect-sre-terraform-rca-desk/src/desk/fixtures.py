"""Synthetic estate: a contact-center platform on Amazon Connect. Shapes follow `terraform show -json`, CloudTrail and CloudWatch."""

PLANS = {
    "safe-queue-change": {
        "title": "Add an overflow queue and raise a Lambda timeout",
        "resource_changes": [
            {"address": "aws_connect_queue.overflow", "type": "aws_connect_queue", "actions": ["create"], "after": {"name": "overflow"}},
            {"address": "aws_lambda_function.lookup_customer", "type": "aws_lambda_function", "actions": ["update"], "before": {"timeout": 3}, "after": {"timeout": 8}},
        ],
    },
    "risky-replace": {
        "title": "Rename the production Connect instance alias and tighten the recordings bucket",
        "resource_changes": [
            {"address": "aws_connect_instance.prod", "type": "aws_connect_instance", "actions": ["delete", "create"], "before": {"instance_alias": "acme-contact"}, "after": {"instance_alias": "acme-contact-prod"}},
            {"address": "aws_connect_phone_number.main", "type": "aws_connect_phone_number", "actions": ["delete", "create"], "before": {"country_code": "US"}, "after": {"country_code": "US"}},
            {"address": "aws_s3_bucket.recordings", "type": "aws_s3_bucket", "actions": ["update"], "before": {"versioning": True}, "after": {"versioning": False}},
            {"address": "aws_security_group_rule.agent_api", "type": "aws_security_group_rule", "actions": ["create"], "after": {"cidr_blocks": ["0.0.0.0/0"], "from_port": 443}},
        ],
    },
    "flow-replace": {
        "title": "Inbound contact flow replaced and key rotation switched off",
        "resource_changes": [
            {"address": "aws_connect_contact_flow.inbound", "type": "aws_connect_contact_flow", "actions": ["delete", "create"], "before": {"name": "inbound"}, "after": {"name": "inbound"}},
            {"address": "aws_kms_key.recordings", "type": "aws_kms_key", "actions": ["update"], "before": {"enable_key_rotation": True}, "after": {"enable_key_rotation": False}},
        ],
    },
}

INCIDENTS = {
    "flow-change-drop": {
        "title": "Answered contacts fell to zero after a flow publish",
        "onset": "10:07",
        "metrics": [("10:00", 118), ("10:02", 121), ("10:04", 119), ("10:06", 117), ("10:08", 4), ("10:10", 2), ("10:12", 3)],
        "metric": "ContactsHandled",
        "events": [
            ("09:41", "UpdateInstanceAttribute", "ops-bot", "recording retention 90d to 120d"),
            ("10:05", "UpdateContactFlowContent", "deploy-pipeline", "inbound flow: new Lambda lookup_customer step"),
            ("10:06", "UpdateFunctionConfiguration", "deploy-pipeline", "lookup_customer reserved concurrency 0"),
            ("10:15", "UpdateFunctionConfiguration", "oncall-sre", "lookup_customer reserved concurrency 50"),
        ],
        "recovery": ("10:16", 116),
    },
    "unrelated-change": {
        "title": "Latency alarm with only an unrelated change in the window",
        "onset": "14:30",
        "metrics": [("14:20", 95), ("14:24", 96), ("14:28", 94), ("14:32", 90), ("14:36", 91)],
        "metric": "ContactsHandled",
        "events": [("11:10", "PutBucketLifecycle", "ops-bot", "recordings lifecycle to Glacier after 365d")],
        "recovery": None,
    },
}

DR_DRILLS = {
    "pass": {"title": "Quarterly failover to the standby Region", "last_backup": "01:50", "outage": "02:00", "restore_start": "02:05", "healthy": "02:41", "data_validated": True},
    "slow": {"title": "Failover with a stale replica", "last_backup": "00:30", "outage": "02:00", "restore_start": "02:20", "healthy": "03:30", "data_validated": True},
    "unvalidated": {"title": "Fast failover, nobody checked the contact data", "last_backup": "01:55", "outage": "02:00", "restore_start": "02:03", "healthy": "02:30", "data_validated": False},
}
RTO_MIN, RPO_MIN = 60, 15
