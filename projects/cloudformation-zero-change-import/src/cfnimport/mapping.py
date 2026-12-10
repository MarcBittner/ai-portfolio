"""Which Terraform resource each CloudFormation type becomes, attribute by attribute.

`replaces` marks attributes the AWS provider cannot change in place: a difference means destroy and recreate.
`default` is what the provider assumes when the code says nothing, so silence can still be a change.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def _same(v):
    return v


def _int(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return v


def _bool(v):
    return v.lower() == "true" if isinstance(v, str) and v.lower() in ("true", "false") else v


def _tags(v):
    if not isinstance(v, list):
        return v
    return {str(t["Key"]): str(t.get("Value", "")) for t in v if isinstance(t, dict) and "Key" in t}


def _ingress(v):
    if not isinstance(v, list):
        return v
    rules = []
    for r in v:
        if not isinstance(r, dict):
            continue
        cidr = r.get("CidrIp")
        rules.append({"protocol": str(r.get("IpProtocol", "tcp")), "from_port": _int(r.get("FromPort", 0)), "to_port": _int(r.get("ToPort", 0)),
                      "cidr_blocks": [cidr] if cidr else []})
    return sorted(rules, key=lambda x: (str(x["from_port"]), str(x["cidr_blocks"])))


def _versioning(v):
    return v.get("Status", "Suspended") if isinstance(v, dict) else v


@dataclass(frozen=True)
class Attr:
    cfn: str
    tf: str
    convert: object = _same
    replaces: bool = False
    default: object = None


@dataclass(frozen=True)
class Kind:
    tf_type: str
    attrs: tuple[Attr, ...]
    holds_data: bool = False
    extra: tuple[str, ...] = field(default=())


KINDS: dict[str, Kind] = {
    "AWS::RDS::DBInstance": Kind("aws_db_instance", (
        Attr("DBInstanceIdentifier", "identifier"),
        Attr("Engine", "engine", replaces=True),
        Attr("EngineVersion", "engine_version", str),
        Attr("DBInstanceClass", "instance_class"),
        Attr("AllocatedStorage", "allocated_storage", _int),
        Attr("MasterUsername", "username", replaces=True),
        Attr("StorageEncrypted", "storage_encrypted", _bool, replaces=True, default=False),
        Attr("MultiAZ", "multi_az", _bool, default=False),
        Attr("BackupRetentionPeriod", "backup_retention_period", _int),
        Attr("DeletionProtection", "deletion_protection", _bool, default=False),
        Attr("PubliclyAccessible", "publicly_accessible", _bool, default=False),
        Attr("Tags", "tags", _tags, default={}),
    ), holds_data=True, extra=("  lifecycle {", "    ignore_changes  = [password]", "    prevent_destroy = true", "  }")),
    "AWS::S3::Bucket": Kind("aws_s3_bucket", (
        Attr("BucketName", "bucket", replaces=True),
        Attr("Tags", "tags", _tags, default={}),
    ), holds_data=True, extra=("  lifecycle {", "    prevent_destroy = true", "  }")),
    "AWS::SQS::Queue": Kind("aws_sqs_queue", (
        Attr("QueueName", "name", replaces=True),
        Attr("FifoQueue", "fifo_queue", _bool, replaces=True, default=False),
        Attr("VisibilityTimeout", "visibility_timeout_seconds", _int, default=30),
        Attr("MessageRetentionPeriod", "message_retention_seconds", _int, default=345600),
        Attr("Tags", "tags", _tags, default={}),
    ), holds_data=True),
    "AWS::EC2::SecurityGroup": Kind("aws_security_group", (
        Attr("GroupName", "name", replaces=True),
        Attr("GroupDescription", "description", replaces=True, default="Managed by Terraform"),
        Attr("VpcId", "vpc_id", replaces=True),
        Attr("SecurityGroupIngress", "ingress", _ingress, default=[]),
        Attr("Tags", "tags", _tags, default={}),
    )),
    "AWS::SNS::Topic": Kind("aws_sns_topic", (
        Attr("TopicName", "name", replaces=True),
        Attr("DisplayName", "display_name", default=""),
        Attr("Tags", "tags", _tags, default={}),
    )),
}

VERSIONING = Attr("VersioningConfiguration", "status", _versioning)
