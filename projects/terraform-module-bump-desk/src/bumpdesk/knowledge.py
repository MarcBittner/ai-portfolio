"""What the tool knows about each AWS resource type.

`names` say which real object it is. When they are equal on both sides, the object is the same.
`within` must also agree when both sides are known (a queue name inside one account, a rule inside one group).
`forces` lists arguments that AWS provider 5.x can only change by replacing the resource. Terraform does not
publish this list in the plan or the provider schema, so it is kept here and checked by the re-plan.
"""

from dataclasses import dataclass, field

DATA, ADDRESS, SERVICE, ROUTINE, UNKNOWN = "data", "address", "service", "routine", "unknown"


@dataclass(frozen=True)
class Kind:
    impact: str
    loses: str
    names: tuple[str, ...] = ()
    within: tuple[str, ...] = ()
    forces: tuple[str, ...] = ()
    defaults: dict = field(default_factory=dict)


KINDS: dict[str, Kind] = {
    "aws_db_instance": Kind(DATA, "the database and its data", ("identifier",), forces=(
        "storage_encrypted", "kms_key_id", "engine", "username", "db_name", "availability_zone",
        "character_set_name", "timezone", "snapshot_identifier")),
    "aws_rds_cluster": Kind(DATA, "the database cluster and its data", ("cluster_identifier",), forces=(
        "cluster_identifier", "storage_encrypted", "kms_key_id", "master_username", "database_name", "engine",
        "db_subnet_group_name", "availability_zones", "snapshot_identifier")),
    "aws_dynamodb_table": Kind(DATA, "the table and its items", ("name",), forces=("name", "hash_key", "range_key")),
    "aws_efs_file_system": Kind(DATA, "the file system and its files", ("creation_token",), forces=(
        "creation_token", "encrypted", "kms_key_id", "performance_mode", "availability_zone_name")),
    "aws_elasticache_replication_group": Kind(DATA, "the cache and what is in it", ("replication_group_id",), forces=(
        "replication_group_id", "at_rest_encryption_enabled", "kms_key_id", "subnet_group_name")),
    "aws_s3_bucket": Kind(DATA, "the bucket and its objects", ("bucket",), forces=("bucket", "object_lock_enabled")),
    "aws_sqs_queue": Kind(DATA, "every message still in the queue", ("name",), forces=("name", "fifo_queue")),
    "aws_kms_key": Kind(DATA, "the key, and with it everything it encrypts", forces=(
        "customer_master_key_spec", "key_usage", "custom_key_store_id", "multi_region", "xks_key_id")),
    "aws_secretsmanager_secret": Kind(DATA, "the secret", ("name",), forces=("name",)),
    "aws_ecr_repository": Kind(DATA, "the images in the repository", ("name",), forces=(
        "name", "encryption_configuration")),
    "aws_ssm_parameter": Kind(DATA, "the parameter value", ("name",), forces=("name",)),
    "aws_eip": Kind(ADDRESS, "a public address that partners may have on an allow list", forces=(
        "domain", "address", "network_border_group", "public_ipv4_pool")),
    "aws_nat_gateway": Kind(ADDRESS, "outbound traffic of a zone while it is rebuilt", forces=(
        "allocation_id", "subnet_id", "connectivity_type", "private_ip")),
    "aws_lb": Kind(ADDRESS, "the load balancer and its DNS name", ("name",), forces=(
        "name", "internal", "load_balancer_type")),
    "aws_route53_zone": Kind(ADDRESS, "the zone and its name servers", ("name",), forces=("name",)),
    "aws_route53_record": Kind(ADDRESS, "the DNS record while it is recreated", ("name", "type"), ("zone_id",), forces=(
        "name", "zone_id", "set_identifier")),
    "aws_vpc": Kind(SERVICE, "the network and everything in it", ("cidr_block",), forces=(
        "cidr_block", "ipv4_ipam_pool_id")),
    "aws_subnet": Kind(SERVICE, "the subnet and every interface in it", ("cidr_block",), ("vpc_id",), forces=(
        "vpc_id", "cidr_block", "availability_zone", "availability_zone_id", "ipv6_native", "outpost_arn")),
    "aws_internet_gateway": Kind(SERVICE, "the way in and out of the network"),
    "aws_security_group": Kind(SERVICE, "the group and the rules that use it", ("name",), ("vpc_id",), forces=(
        "name", "description", "vpc_id")),
    "aws_db_subnet_group": Kind(SERVICE, "the group the database is placed with", ("name",), forces=("name",)),
    "aws_ecs_cluster": Kind(SERVICE, "the cluster and its running tasks", ("name",), forces=("name",)),
    "aws_ecs_service": Kind(SERVICE, "every running task of the service", ("name",), ("cluster",), forces=(
        "name", "cluster", "launch_type", "scheduling_strategy"),
        defaults={"propagate_tags": "NONE", "deployment_controller": [{"type": "ECS"}]}),
    "aws_lambda_function": Kind(SERVICE, "the function while it is recreated", ("function_name",), forces=(
        "function_name", "package_type")),
    "aws_lb_target_group": Kind(SERVICE, "the targets behind the load balancer", ("name",), forces=(
        "name", "port", "protocol", "vpc_id", "target_type")),
    "aws_iam_role": Kind(SERVICE, "the role and the sessions that use it", ("name",), forces=("name", "path")),
    "aws_iam_role_policy_attachment": Kind(SERVICE, "a permission while it is recreated", ("policy_arn",), ("role",),
                                           forces=("role", "policy_arn")),
    "aws_iam_role_policy": Kind(SERVICE, "a permission while it is recreated", ("name",), ("role",), forces=(
        "name", "role")),
    "aws_sns_topic": Kind(SERVICE, "the topic and its subscriptions", ("name",), forces=("name", "fifo_topic")),
    "aws_kms_alias": Kind(SERVICE, "the name that callers use for the key", ("name",), forces=("name",)),
    "aws_cloudwatch_log_group": Kind(DATA, "the logs in the group", ("name",), forces=("name", "log_group_class")),
    "aws_cloudwatch_metric_alarm": Kind(SERVICE, "the alarm that would page someone", ("alarm_name",), forces=(
        "alarm_name",)),
    # Every edit of a task definition is a new revision. Holding a release for that teaches people to ignore the gate.
    "aws_ecs_task_definition": Kind(ROUTINE, "nothing: a new revision is registered", ("family",), forces=(
        "family", "container_definitions", "cpu", "memory", "network_mode", "execution_role_arn", "task_role_arn",
        "requires_compatibilities", "volume", "runtime_platform")),
}

NOT_KNOWN = Kind(UNKNOWN, "something this tool has no entry for")


def kind_of(resource_type: str) -> Kind:
    return KINDS.get(resource_type, NOT_KNOWN)
