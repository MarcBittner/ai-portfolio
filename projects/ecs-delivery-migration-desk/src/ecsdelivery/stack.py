"""Terraform stacks for an AWS container platform: reusable modules, per-environment stacks, and a plan reviewer.

The stacks and plans are synthetic illustrations; nothing is applied to an AWS account."""

from __future__ import annotations

MODULES: dict[str, dict] = {
    "network": {
        "source": "./modules/network",
        "version": "1.4.0",
        "resources": ["aws_vpc", "aws_subnet", "aws_security_group", "aws_vpc_endpoint"],
        "description": "Private subnets, one NAT gateway per environment, interface endpoints for ECR, S3, Secrets Manager and CloudWatch Logs.",
    },
    "service": {
        "source": "./modules/service",
        "version": "2.1.0",
        "resources": ["aws_ecs_cluster", "aws_ecs_task_definition", "aws_ecs_service", "aws_iam_role", "aws_lb", "aws_lb_target_group", "aws_lb_listener", "aws_service_discovery_service", "aws_cloudwatch_log_group"],
        "description": "ECS Fargate service behind an ALB, task and execution IAM roles, Cloud Map registration and log group.",
    },
    "storage": {
        "source": "./modules/storage",
        "version": "1.2.0",
        "resources": ["aws_kms_key", "aws_s3_bucket", "aws_s3_bucket_public_access_block", "aws_s3_bucket_versioning"],
        "description": "Private S3 bucket encrypted with a customer-managed KMS key, versioning and public access blocked.",
    },
    "secrets": {
        "source": "./modules/secrets",
        "version": "1.1.0",
        "resources": ["aws_secretsmanager_secret", "aws_secretsmanager_secret_policy"],
        "description": "Secret containers and rotation config; no secret values in Terraform state or outputs.",
    },
    "data": {
        "source": "./modules/data",
        "version": "1.3.0",
        "resources": ["aws_db_instance", "aws_db_subnet_group", "aws_db_parameter_group"],
        "description": "Encrypted RDS PostgreSQL instance with backup retention, deletion protection and Performance Insights.",
    },
    "stream": {
        "source": "./modules/stream",
        "version": "1.0.0",
        "resources": ["aws_msk_cluster", "aws_msk_configuration"],
        "description": "MSK cluster with TLS in transit, encryption at rest and per-environment broker count.",
    },
    "ci-oidc": {
        "source": "./modules/ci-oidc",
        "version": "1.5.0",
        "resources": ["aws_iam_openid_connect_provider", "aws_iam_role", "aws_iam_role_policy"],
        "description": "GitHub OIDC provider plus one deploy role per environment, scoped to the environment's ECS service and task definition.",
    },
}

ENVS: dict[str, dict] = {
    "dev": {
        "account": "111122223333",
        "region": "us-east-1",
        "desired_count": 1,
        "db_class": "db.t4g.micro",
        "db_multi_az": False,
        "deletion_protection": True,
        "brokers": 1,
        "log_retention_days": 14,
        "modules": ["network", "service", "storage", "secrets", "data", "stream", "ci-oidc"],
        "deploy_role_var": "DEPLOY_ROLE_DEV",
        "approval": "none (automatic after dev smoke test)",
    },
    "staging": {
        "account": "222233334444",
        "region": "us-east-1",
        "desired_count": 2,
        "db_class": "db.t4g.small",
        "db_multi_az": False,
        "deletion_protection": True,
        "brokers": 3,
        "log_retention_days": 30,
        "modules": ["network", "service", "storage", "secrets", "data", "stream", "ci-oidc", "cloudwatch-alarms"],
        "deploy_role_var": "DEPLOY_ROLE_STAGING",
        "approval": "auto-deploy after dev passes; promotion is by image digest",
    },
    "prod": {
        "account": "333344445555",
        "region": "us-east-1",
        "desired_count": 4,
        "db_class": "db.r6g.large",
        "db_multi_az": True,
        "deletion_protection": True,
        "brokers": 3,
        "log_retention_days": 90,
        "modules": ["network", "service", "storage", "secrets", "data", "stream", "ci-oidc", "cloudwatch-alarms"],
        "deploy_role_var": "DEPLOY_ROLE_PROD",
        "approval": "required reviewers on the GitHub production environment",
    },
}
ENV_ORDER = ["dev", "staging", "prod"]


def render(env: str) -> dict:
    """Render the per-environment stack as module calls and the resources each module owns."""
    e = ENVS[env]
    lines = [
        f'# stacks/{env}/main.tf -- generated from reusable modules, one state file per environment',
        'terraform {',
        '  required_version = ">= 1.7"',
        '  backend "s3" {',
        f'    bucket = "platform-tfstate-{e["account"]}-{e["region"]}"',
        f'    key    = "platform/{env}/terraform.tfstate"',
        f'    region = "{e["region"]}"',
        '  }',
        '}',
        '',
        'locals {',
        f'  environment = "{env}"',
        f'  account_id  = "{e["account"]}"',
        f'  region      = "{e["region"]}"',
        '}',
        '',
    ]
    for name in e["modules"]:
        m = MODULES.get(name)
        if not m:
            lines += [f'module "{name}" {{', f'  source = "./modules/{name}"', f'  environment = "{env}"', '}', '']
            continue
        lines += [f'module "{name}" {{', f'  source  = "{m["source"]}"', f'  version = "{m["version"]}"', f'  environment = "{env}"']
        if name == "service":
            lines += [f'  desired_count = {e["desired_count"]}', '  launch_type = "FARGATE"', '  cpu = 512', '  memory = 1024', '  health_check_path = "/health"']
        if name == "data":
            lines += [f'  instance_class = "{e["db_class"]}"', f'  multi_az = {str(e["db_multi_az"]).lower()}', f'  deletion_protection = {str(e["deletion_protection"]).lower()}', '  storage_encrypted = true']
        if name == "stream":
            lines += [f'  broker_count = {e["brokers"]}', '  encryption_in_transit = "TLS"', '  encryption_at_rest_kms_key = module.storage.kms_key_arn']
        if name == "ci-oidc":
            lines += [f'  environment_role_var = "{e["deploy_role_var"]}"', '  subject_filter = "repo:platform/claims-system:environment:' + env + '"']
        lines += ['}', '']
    resources = sorted({r for n in e["modules"] if n in MODULES for r in MODULES[n]["resources"]})
    return {
        "env": env,
        "account": e["account"],
        "region": e["region"],
        "modules": [{"name": n, "call": True, **MODULES.get(n, {"version": "local", "resources": [], "description": "Environment-only add-on"})} for n in e["modules"]],
        "resources": resources,
        "approval": e["approval"],
        "hcl": "\n".join(lines).rstrip() + "\n",
    }


STATEFUL = ("aws_msk_cluster", "aws_db_instance", "aws_rds_cluster", "aws_elasticache_replication_group", "aws_s3_bucket")

PLANS: dict[str, dict] = {
    "dev-add-worker": {
        "title": "dev: add a queue worker and a backlog alarm",
        "env": "dev",
        "guided": True,
        "changes": [
            {"addr": "aws_ecs_service.worker", "action": "create", "attrs": {}},
            {"addr": "aws_cloudwatch_metric_alarm.queue_backlog", "action": "create", "attrs": {}},
        ],
    },
    "staging-scale-capacity": {
        "title": "staging: raise API capacity and shorten log retention before a load test",
        "env": "staging",
        "guided": True,
        "changes": [
            {"addr": "aws_appautoscaling_target.api", "action": "update", "attrs": {"max_capacity": [6, 14], "min_capacity": [2, 4]}},
            {"addr": "aws_db_instance.claims", "action": "update", "attrs": {"deletion_protection": [True, False]}},
            {"addr": "aws_cloudwatch_log_group.api", "action": "update", "attrs": {"retention_in_days": [30, 7]}},
        ],
    },
    "prod-rds-upgrade": {
        "title": "prod: upgrade the claims database engine in place",
        "env": "prod",
        "guided": True,
        "changes": [
            {"addr": "aws_db_instance.claims", "action": "replace", "attrs": {"engine_version": ["15.4", "16.2"]}},
            {"addr": "aws_security_group_rule.db_from_bastion", "action": "update", "attrs": {"cidr_blocks": [["10.20.0.0/16"], ["0.0.0.0/0"]], "from_port": [5432, 5432]}},
            {"addr": "aws_iam_policy.gitops_deploy", "action": "update", "attrs": {"policy.Action": [["ecs:UpdateService", "ecs:DescribeServices"], ["*"]]}},
            {"addr": "aws_s3_bucket.claims_documents", "action": "update", "attrs": {"block_public_acls": [True, False]}},
        ],
    },
    "prod-ci-oidc-role": {
        "title": "prod: add a CI deploy role and rotate a secret",
        "env": "prod",
        "guided": False,
        "changes": [
            {"addr": "aws_iam_access_key.ci_deploy", "action": "create", "attrs": {}},
            {"addr": "aws_iam_role.ci_deploy", "action": "update", "attrs": {"assume_role_policy.Condition.StringEquals.token.actions.githubusercontent.com:sub": ["repo:platform/claims-system:environment:prod", "repo:platform/claims-system:ref:refs/heads/*"]}},
            {"addr": "aws_secretsmanager_secret_version.db", "action": "update", "attrs": {"secret_string": ["<managed>", "plaintext-password-value"]}},
            {"addr": "aws_cloudwatch_log_group.api", "action": "update", "attrs": {"retention_in_days": [90, 7]}},
        ],
    },
}


def review(plan_id: str) -> dict:
    plan = PLANS[plan_id]
    findings: list[dict] = []
    for ch in plan["changes"]:
        rtype = ch["addr"].split(".")[0]
        name = ch["addr"]
        if ch["action"] in ("replace", "delete") and rtype in STATEFUL:
            findings.append({"severity": "block", "addr": name, "rule": "stateful-destroy", "text": f"{ch['action']} of a stateful resource ({rtype}) would drop data or live connections; migrate with a second resource instead"})
        if rtype == "aws_iam_access_key" and ch["action"] in ("create", "update"):
            findings.append({"severity": "block", "addr": name, "rule": "long-lived-credential", "text": "long-lived IAM access key created for CI; use GitHub OIDC role assumption instead"})
        for attr, (old, new) in ch["attrs"].items():
            if attr == "cidr_blocks" and "0.0.0.0/0" in new:
                findings.append({"severity": "block", "addr": name, "rule": "open-ingress", "text": f"ingress opened from {old[0]} to 0.0.0.0/0 on port {ch['attrs'].get('from_port', [0])[0]}"})
            if attr.endswith("Action") and "*" in new:
                findings.append({"severity": "block", "addr": name, "rule": "iam-wildcard", "text": "IAM action widened to *: not least privilege"})
            if attr.endswith(":sub") and isinstance(new, str) and ("refs/heads/*" in new or new.endswith(":*")):
                findings.append({"severity": "block", "addr": name, "rule": "oidc-subject-wildcard", "text": "OIDC trust policy accepts any branch; scope the subject to the protected environment or a release tag"})
            if attr in ("block_public_acls", "block_public_policy", "restrict_public_buckets") and new is False:
                findings.append({"severity": "block", "addr": name, "rule": "public-bucket", "text": f"{attr} turned off: bucket could become public"})
            if attr == "storage_encrypted" and new is False:
                findings.append({"severity": "block", "addr": name, "rule": "unencrypted-storage", "text": "storage encryption turned off on a stateful resource"})
            if attr == "secret_string":
                findings.append({"severity": "block", "addr": name, "rule": "hardcoded-secret", "text": "secret value written in Terraform; store the value in Secrets Manager, not in code or state"})
            if attr == "deletion_protection" and new is False:
                findings.append({"severity": "warn", "addr": name, "rule": "protection-off", "text": f"deletion protection turned off on {plan['env']} database"})
            if attr in ("max_capacity", "max_size") and old and new > old * 2:
                findings.append({"severity": "warn", "addr": name, "rule": "cost-jump", "text": f"capacity ceiling more than doubles ({old} to {new}); check the budget impact"})
            if attr == "retention_in_days" and new < 30:
                findings.append({"severity": "warn", "addr": name, "rule": "log-retention", "text": f"log retention drops to {new} days, below the 30-day floor for incident review"})
    verdict = "block" if any(f["severity"] == "block" for f in findings) else ("needs_review" if findings else "pass")
    counts = {a: sum(1 for c in plan["changes"] if c["action"] == a) for a in ("create", "update", "replace", "delete")}
    return {"plan": plan_id, "title": plan["title"], "env": plan["env"], "changes": plan["changes"], "counts": counts, "findings": findings, "verdict": verdict,
            "verdicts": {"pass": "safe to apply", "needs_review": "peer review before apply", "block": "do not apply"}}
