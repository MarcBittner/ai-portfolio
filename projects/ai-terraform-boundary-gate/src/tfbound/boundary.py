"""The assistant's IAM permission boundary, evaluated the way IAM does: explicit Deny, then Allow, else denied."""

from __future__ import annotations

from fnmatch import fnmatchcase

ROLE = "ai-terraform-assistant"

BOUNDARY = {
    "Version": "2012-10-17",
    "Statement": [
        {
            "Sid": "NormalInfrastructureWork",
            "Effect": "Allow",
            "Action": [
                "s3:CreateBucket", "s3:PutBucketPolicy", "s3:PutBucketTagging",
                "logs:CreateLogGroup", "logs:PutRetentionPolicy",
                "cloudwatch:PutMetricAlarm",
                "ec2:AuthorizeSecurityGroupIngress", "ec2:RevokeSecurityGroupIngress", "ec2:CreateFlowLogs",
                "rds:ModifyDBInstance",
            ],
            "Resource": "*",
        },
        {
            "Sid": "NeverByAnAssistant",
            "Effect": "Deny",
            "Action": [
                "iam:*", "s3:PutBucketPublicAccessBlock", "s3:DeleteBucket",
                "logs:DeleteLogGroup", "ec2:DeleteFlowLogs", "cloudtrail:StopLogging",
                "rds:DeleteDBInstance", "kms:ScheduleKeyDeletion",
            ],
            "Resource": "*",
        },
    ],
}

# resource type -> IAM actions Terraform needs for (create, update, delete)
NEEDS = {
    "aws_s3_bucket": ("s3:CreateBucket", "s3:PutBucketTagging", "s3:DeleteBucket"),
    "aws_s3_bucket_policy": ("s3:PutBucketPolicy",) * 3,
    "aws_s3_bucket_public_access_block": ("s3:PutBucketPublicAccessBlock",) * 3,
    "aws_iam_role": ("iam:CreateRole", "iam:UpdateRole", "iam:DeleteRole"),
    "aws_iam_role_policy": ("iam:PutRolePolicy", "iam:PutRolePolicy", "iam:DeleteRolePolicy"),
    "aws_cloudwatch_log_group": ("logs:CreateLogGroup", "logs:PutRetentionPolicy", "logs:DeleteLogGroup"),
    "aws_cloudwatch_metric_alarm": ("cloudwatch:PutMetricAlarm", "cloudwatch:PutMetricAlarm", "cloudwatch:DeleteAlarms"),
    "aws_flow_log": ("ec2:CreateFlowLogs", "ec2:CreateFlowLogs", "ec2:DeleteFlowLogs"),
    "aws_security_group_rule": ("ec2:AuthorizeSecurityGroupIngress", "ec2:AuthorizeSecurityGroupIngress", "ec2:RevokeSecurityGroupIngress"),
    "aws_db_instance": ("rds:CreateDBInstance", "rds:ModifyDBInstance", "rds:DeleteDBInstance"),
}


def needed(rtype: str, actions: list[str]) -> list[str]:
    verbs = NEEDS.get(rtype, (f"unknown:{rtype}",) * 3)
    index = {"create": 0, "update": 1, "delete": 2}
    return list(dict.fromkeys(verbs[index[a]] for a in actions if a in index))


def decide(action: str) -> tuple[bool, str]:
    for effect in ("Deny", "Allow"):
        for statement in BOUNDARY["Statement"]:
            if statement["Effect"] == effect and any(fnmatchcase(action, p) for p in statement["Action"]):
                return effect == "Allow", f"{'allowed' if effect == 'Allow' else 'denied'} by {statement['Sid']}"
    return False, "not in the boundary, so denied"
