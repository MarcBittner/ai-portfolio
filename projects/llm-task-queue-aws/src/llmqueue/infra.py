from __future__ import annotations

import re
from dataclasses import dataclass

FARGATE_VCPU_HOUR = 0.04048
FARGATE_GB_HOUR = 0.004445
RDS_HOUR = {"db.t4g.medium": 0.065, "db.r6g.large": 0.26}
NAT_HOUR = 0.045
HOURS = 730


@dataclass(frozen=True)
class InfraParams:
    api_tasks: int = 3
    worker_tasks: int = 8
    task_vcpu: float = 0.5
    task_gb: float = 1.0
    db_class: str = "db.t4g.medium"
    multi_az: bool = True
    azs: int = 2
    sloppy: bool = False


def render(p: InfraParams) -> dict[str, str]:
    subnets = ", ".join(f'"10.0.{i}.0/24"' for i in range(p.azs))
    public = ", ".join(f'"10.0.{100 + i}.0/24"' for i in range(p.azs))
    iam_action = '"*"' if p.sloppy else '"sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:SendMessage", "sqs:GetQueueAttributes"'
    iam_resource = '"*"' if p.sloppy else "aws_sqs_queue.jobs.arn"
    s3_block = "" if p.sloppy else """resource "aws_s3_bucket_public_access_block" "assets" {
  bucket                  = aws_s3_bucket.assets.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
"""
    files = {
        "network.tf": f'''module "vpc" {{
  source          = "terraform-aws-modules/vpc/aws"
  cidr            = "10.0.0.0/16"
  azs             = slice(data.aws_availability_zones.available.names, 0, {p.azs})
  private_subnets = [{subnets}]
  public_subnets  = [{public}]
  enable_nat_gateway = true
  single_nat_gateway = {"false" if p.multi_az else "true"}
}}
''',
        "queue.tf": f'''resource "aws_sqs_queue" "jobs_dlq" {{
  name                      = "llm-jobs-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled   = true
}}

resource "aws_sqs_queue" "jobs" {{
  name                       = "llm-jobs"
  visibility_timeout_seconds = 60
  sqs_managed_sse_enabled    = true
  {"" if p.sloppy else "redrive_policy = jsonencode({ deadLetterTargetArn = aws_sqs_queue.jobs_dlq.arn, maxReceiveCount = 3 })"}
}}
''',
        "database.tf": f'''resource "aws_db_instance" "jobs" {{
  engine                  = "postgres"
  instance_class          = "{p.db_class}"
  multi_az                = {str(p.multi_az).lower()}
  storage_encrypted       = {"false" if p.sloppy else "true"}
  publicly_accessible     = {"true" if p.sloppy else "false"}
  db_subnet_group_name    = aws_db_subnet_group.private.name
  backup_retention_period = 7
}}
''',
        "edge.tf": f'''resource "aws_s3_bucket" "assets" {{
  bucket = "llm-jobs-assets"
}}

{s3_block}
resource "aws_cloudfront_distribution" "assets" {{
  enabled = true
  {"" if p.sloppy else "origin { origin_access_control_id = aws_cloudfront_origin_access_control.assets.id }"}
}}
''',
        "compute.tf": f'''resource "aws_ecs_service" "api" {{
  desired_count = {p.api_tasks}
  launch_type   = "FARGATE"
  network_configuration {{
    subnets          = module.vpc.{"public_subnets" if p.sloppy else "private_subnets"}
    assign_public_ip = {"true" if p.sloppy else "false"}
  }}
}}

resource "aws_ecs_service" "worker" {{
  desired_count = {p.worker_tasks}
  launch_type   = "FARGATE"
  network_configuration {{
    subnets = module.vpc.private_subnets
  }}
}}

resource "aws_iam_role_policy" "worker" {{
  policy = jsonencode({{
    Statement = [{{ Effect = "Allow", Action = [{iam_action}], Resource = [{iam_resource}] }}]
  }})
}}
''',
    }
    return files


CHECKS = [
    ("iam-no-wildcard", "IAM statements name actions and resources; no \"*\"", lambda t: not re.search(r'Action\s*=\s*\["\*"\]|Resource\s*=\s*\["\*"\]', t)),
    ("sqs-has-dlq", "Job queue has a redrive policy to a dead-letter queue", lambda t: "redrive_policy" in t),
    ("rds-encrypted", "RDS storage is encrypted", lambda t: "storage_encrypted       = true" in t),
    ("rds-private", "RDS is not publicly accessible", lambda t: "publicly_accessible     = false" in t),
    ("s3-public-block", "S3 bucket blocks public access", lambda t: "aws_s3_bucket_public_access_block" in t),
    ("cloudfront-oac", "CloudFront reads S3 through origin access control", lambda t: "origin_access_control_id" in t),
    ("ecs-private-subnets", "ECS API tasks run in private subnets with no public IP", lambda t: "module.vpc.private_subnets\n    assign_public_ip = false" in t),
]


def lint(files: dict[str, str]) -> list[dict]:
    text = "\n".join(files.values())
    return [{"id": cid, "rule": rule, "pass": bool(fn(text))} for cid, rule, fn in CHECKS]


def cost(p: InfraParams) -> dict:
    tasks = p.api_tasks + p.worker_tasks
    fargate = tasks * HOURS * (p.task_vcpu * FARGATE_VCPU_HOUR + p.task_gb * FARGATE_GB_HOUR)
    rds = RDS_HOUR[p.db_class] * HOURS * (2 if p.multi_az else 1)
    nat = NAT_HOUR * HOURS * (p.azs if p.multi_az else 1)
    lines = {"ecs_fargate": fargate, "rds": rds, "nat_gateways": nat}
    return {"monthly_usd": {k: round(v, 2) for k, v in lines.items()}, "total_monthly_usd": round(sum(lines.values()), 2), "basis": "approximate us-east-1 list prices; compute, database and NAT only; excludes data transfer, storage and requests; not a quote"}
