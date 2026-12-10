"""One spec to a Terragrunt tree, Cloud Run and Fargate modules, Datadog monitors and a pipeline.

Output is text only; nothing here runs Terraform or Terragrunt.
"""

from __future__ import annotations

RUNTIME = {"gcp": "Cloud Run", "aws": "Fargate"}
METRIC = "trace.http.request"


def _id(name: str) -> str:
    return name.replace("-", "_")


def _hcl_list(items: list[str]) -> str:
    return "[" + ", ".join(f'"{i}"' for i in items) + "]"


def roles(spec: dict) -> dict[str, list[str]]:
    """Least-privilege grants per cloud, derived from usage. The request's own role wish is never read."""
    gcp = ["roles/logging.logWriter", "roles/monitoring.metricWriter"]
    aws = ["logs:CreateLogStream", "logs:PutLogEvents"]
    if spec["database"]:
        gcp.append("roles/cloudsql.client")
        aws.append("rds-db:connect")
    if spec["subscribes"]:
        gcp.append("roles/pubsub.subscriber")
        aws += ["sqs:ReceiveMessage", "sqs:DeleteMessage"]
    if spec["secrets"]:
        gcp.append("roles/secretmanager.secretAccessor")
        aws.append("secretsmanager:GetSecretValue")
    return {c: r for c, r in (("gcp", gcp), ("aws", aws)) if c in spec["clouds"]}


def root_hcl() -> str:
    return ('# one remote state per cloud/env folder, so a staging apply cannot touch prod state\n'
            'locals {\n  parts = split("/", path_relative_to_include())\n  cloud = local.parts[0]\n  env   = local.parts[1]\n}\n\n'
            'remote_state {\n  backend = local.cloud == "aws" ? "s3" : "gcs"\n'
            '  config = local.cloud == "aws" ? {\n    bucket  = "tfstate-${local.env}"\n    key     = "${path_relative_to_include()}/terraform.tfstate"\n'
            '    region  = "us-east-1"\n    encrypt = true\n  } : {\n    bucket = "tfstate-${local.env}"\n    prefix = path_relative_to_include()\n  }\n}\n')


def leaf_hcl(spec: dict, cloud: str, env: str) -> str:
    n = spec["name"]
    inputs = [f'  name         = "{n}"', f'  environment  = "{env}"', f'  ingress      = "{spec["ingress"]}"',
              f'  min_replicas = {2 if env == "prod" else 0 if cloud == "gcp" else 1}',
              f'  queues       = {_hcl_list(spec["subscribes"])}']
    if spec["dlq"]:
        inputs.append(f'  max_receive_count = {spec["max_delivery_attempts"] or 5}')
    inputs += [f'  database     = {str(spec["database"]).lower()}',
               f'  secrets      = {_hcl_list(spec["secrets"])}']
    if spec["audit_logs"]:
        inputs.append(f'  audit_retention_days = {(spec["retention_years"] or 0) * 365}')
    inputs.append(f'  tags         = {{ team = "{spec["team"] or "unassigned"}", cost_center = "{spec["cost_center"] or "unassigned"}" }}')
    return (f'include "root" {{\n  path = find_in_parent_folders("root.hcl")\n}}\n\n'
            f'terraform {{\n  source = "../../../modules//{cloud}-service"\n}}\n\ninputs = {{\n' + "\n".join(inputs) + "\n}\n")


def cloud_run_tf(spec: dict) -> str:
    ingress = {"internal": "INGRESS_TRAFFIC_INTERNAL_ONLY", "edge": "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER",
               "public": "INGRESS_TRAFFIC_ALL"}[spec["ingress"]]
    out = ['resource "google_service_account" "svc" {\n  account_id = var.name\n}\n']
    for role in roles(spec | {"clouds": ["gcp"]})["gcp"]:
        out.append(f'resource "google_project_iam_member" "{role.split("/")[1].replace(".", "_")}" {{\n  project = var.project_id\n'
                   f'  role    = "{role}"\n  member  = "serviceAccount:${{google_service_account.svc.email}}"\n}}\n')
    env = "".join(f'      env {{\n        name = "{_id(s).upper()}"\n        value_source {{\n          secret_key_ref {{\n'
                  f'            secret  = "{s}"\n            version = "latest"\n          }}\n        }}\n      }}\n' for s in spec["secrets"])
    out.append('resource "google_cloud_run_v2_service" "svc" {\n  name     = var.name\n  location = var.region\n'
               f'  ingress  = "{ingress}"\n  labels   = var.tags\n  template {{\n    service_account = google_service_account.svc.email\n'
               f'    scaling {{\n      min_instance_count = var.min_replicas\n    }}\n    containers {{\n      image = var.image\n{env}    }}\n  }}\n}}\n')
    for q in spec["subscribes"]:
        dead = ""
        if spec["dlq"]:
            out.append(f'resource "google_pubsub_topic" "{_id(q)}_dead" {{\n  name = "{q}-dlq"\n}}\n')
            dead = f'  dead_letter_policy {{\n    dead_letter_topic     = google_pubsub_topic.{_id(q)}_dead.id\n    max_delivery_attempts = var.max_receive_count\n  }}\n'
        out.append(f'resource "google_pubsub_topic" "{_id(q)}" {{\n  name = "{q}"\n}}\n\n'
                   f'resource "google_pubsub_subscription" "{_id(q)}" {{\n  name  = "${{var.name}}-{q}"\n  topic = google_pubsub_topic.{_id(q)}.id\n{dead}}}\n')
    if spec["database"]:
        out.append('resource "google_sql_database_instance" "db" {\n  name             = "${var.name}-db"\n  database_version = "POSTGRES_16"\n'
                   '  settings {\n    tier = var.db_tier\n    ip_configuration {\n      ipv4_enabled    = false\n      private_network = var.vpc_id\n    }\n'
                   '    backup_configuration {\n      enabled = true\n    }\n  }\n}\n')
    if spec["ingress"] == "edge":
        out.append('resource "google_compute_security_policy" "edge" {\n  name = "${var.name}-armor"\n}\n')
    if spec["audit_logs"]:
        out.append('resource "google_logging_project_bucket_config" "audit" {\n  project        = var.project_id\n  location       = "global"\n'
                   '  bucket_id      = "${var.name}-audit"\n  retention_days = var.audit_retention_days\n}\n')
    return "\n".join(out)


def fargate_tf(spec: dict) -> str:
    actions = _hcl_list(roles(spec | {"clouds": ["aws"]})["aws"])
    out = ['resource "aws_iam_role" "task" {\n  name               = "${var.name}-${var.environment}-task"\n'
           '  assume_role_policy = data.aws_iam_policy_document.ecs_assume.json\n  tags               = var.tags\n}\n',
           'resource "aws_iam_role_policy" "task" {\n  role = aws_iam_role.task.id\n  policy = jsonencode({\n    Version = "2012-10-17"\n'
           f'    Statement = [{{ Effect = "Allow", Action = {actions}, Resource = local.own_arns }}]\n  }})\n}}\n']
    secrets = "".join(f'    {{ name = "{_id(s).upper()}", valueFrom = data.aws_secretsmanager_secret.{_id(s)}.arn }},\n' for s in spec["secrets"])
    for s in spec["secrets"]:
        out.append(f'data "aws_secretsmanager_secret" "{_id(s)}" {{\n  name = "{s}"\n}}\n')
    out.append('resource "aws_ecs_task_definition" "svc" {\n  family                   = var.name\n  requires_compatibilities = ["FARGATE"]\n'
               '  network_mode             = "awsvpc"\n  cpu                      = 512\n  memory                   = 1024\n'
               '  task_role_arn            = aws_iam_role.task.arn\n  execution_role_arn       = var.execution_role_arn\n'
               '  container_definitions = jsonencode([{\n    name                   = var.name\n    image                  = var.image\n'
               f'    readonlyRootFilesystem = true\n    user                   = "1001"\n    secrets = [\n{secrets}    ]\n  }}])\n}}\n')
    out.append('resource "aws_ecs_service" "svc" {\n  name            = var.name\n  cluster         = var.cluster_arn\n  launch_type     = "FARGATE"\n'
               '  task_definition = aws_ecs_task_definition.svc.arn\n  desired_count   = var.min_replicas\n'
               '  network_configuration {\n    subnets          = var.private_subnets\n    assign_public_ip = false\n  }\n'
               '  deployment_circuit_breaker {\n    enable   = true\n    rollback = true\n  }\n  tags = var.tags\n}\n')
    for q in spec["subscribes"]:
        redrive = ""
        if spec["dlq"]:
            out.append(f'resource "aws_sqs_queue" "{_id(q)}_dead" {{\n  name                    = "{q}-dlq"\n  sqs_managed_sse_enabled = true\n}}\n')
            redrive = f'  redrive_policy = jsonencode({{ deadLetterTargetArn = aws_sqs_queue.{_id(q)}_dead.arn, maxReceiveCount = var.max_receive_count }})\n'
        out.append(f'resource "aws_sqs_queue" "{_id(q)}" {{\n  name                    = "{q}"\n  sqs_managed_sse_enabled = true\n{redrive}}}\n')
    if spec["database"]:
        out.append('resource "aws_db_instance" "db" {\n  identifier                  = "${var.name}-db"\n  engine                      = "postgres"\n'
                   '  instance_class              = var.db_class\n  allocated_storage           = 20\n  storage_encrypted           = true\n'
                   '  publicly_accessible         = false\n  manage_master_user_password = true\n  username                    = "app"\n  backup_retention_period     = 7\n}\n')
    if spec["ingress"] == "edge":
        out.append('resource "aws_wafv2_web_acl_association" "edge" {\n  resource_arn = aws_lb.svc.arn\n  web_acl_arn  = var.web_acl_arn\n}\n')
    if spec["audit_logs"]:
        out.append('resource "aws_cloudwatch_log_group" "audit" {\n  name              = "/audit/${var.name}"\n  retention_in_days = var.audit_retention_days\n}\n')
    return "\n".join(out)


def datadog_tf(spec: dict) -> str:
    n, team = spec["name"], spec["team"] or "unassigned"
    tags = f'["service:{n}", "team:{team}"]'
    out = []
    slo = spec["slo_target"] or 99.0
    budget = round(1 - slo / 100, 6)
    for cloud in spec["clouds"]:
        for label, long, short, burn in (("fast", "1h", "5m", 14.4), ("slow", "6h", "30m", 6)):
            def ratio(w, c=cloud):
                sel = f"service:{n},cloud:{c}"
                return f"sum(last_{w}):sum:{METRIC}.errors{{{sel}}}.as_count() / sum:{METRIC}.hits{{{sel}}}.as_count()"
            threshold = round(burn * budget, 6)
            out.append(f'resource "datadog_monitor" "{cloud}_{label}_burn" {{\n  name    = "{n} {RUNTIME[cloud]}: {label} error budget burn ({long} and {short})"\n'
                       f'  type    = "composite"\n  query   = "${{datadog_monitor.{cloud}_{label}_long.id}} && ${{datadog_monitor.{cloud}_{label}_short.id}}"\n'
                       f'  message = "{slo}% SLO burning {burn}x. @pagerduty-{team}"\n  tags    = {tags}\n}}\n')
            for kind, w in (("long", long), ("short", short)):
                out.append(f'resource "datadog_monitor" "{cloud}_{label}_{kind}" {{\n  name    = "{n} {cloud} {label} burn input {w}"\n  type    = "query alert"\n'
                           f'  query   = "{ratio(w)} > {threshold}"\n  message = "input to the composite monitor"\n  tags    = {tags}\n}}\n')
        if spec["subscribes"] and spec["dlq"]:
            for q in spec["subscribes"]:
                m = (f"aws.sqs.approximate_number_of_messages_visible{{queuename:{q}-dlq}}" if cloud == "aws"
                     else f"gcp.pubsub.topic.send_message_operation_count{{topic_id:{q}-dlq}}")
                out.append(f'resource "datadog_monitor" "{cloud}_{_id(q)}_dead_letters" {{\n  name    = "{n} {cloud}: dead letters on {q}"\n  type    = "query alert"\n'
                           f'  query   = "sum(last_5m):sum:{m} > 0"\n  message = "A message could not be processed. @slack-{team}"\n  tags    = {tags}\n}}\n')
    return "\n".join(out)


def pipeline_yaml(spec: dict) -> str:
    n = spec["name"]
    jobs = []
    prev = "gate"
    for env in spec["envs"] or ["prod"]:
        auth = ""
        if "gcp" in spec["clouds"]:
            auth += "      - uses: google-github-actions/auth@v2\n        with: { workload_identity_provider: ${{ vars.WIF_PROVIDER }}, service_account: ${{ vars.DEPLOY_SA }} }\n"
        if "aws" in spec["clouds"]:
            auth += "      - uses: aws-actions/configure-aws-credentials@v4\n        with: { role-to-assume: ${{ vars.DEPLOY_ROLE_ARN }}, aws-region: us-east-1 }\n"
        applies = "".join(f"      - run: terragrunt apply -auto-approve\n        working-directory: live/{c}/{env}/{n}\n" for c in spec["clouds"])
        jobs.append(f"  apply-{env}:\n    needs: {prev}\n    if: github.ref == 'refs/heads/main'\n    environment: {env}\n    runs-on: ubuntu-latest\n    steps:\n"
                    f"      - uses: actions/checkout@v4\n{auth}{applies}")
        prev = f"apply-{env}"
    return (f"name: {n}\non:\n  pull_request:\n  push:\n    branches: [main]\npermissions: {{ id-token: write, contents: read }}\njobs:\n"
            "  gate:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n"
            "      - run: terraform fmt -check -recursive modules && terragrunt hclfmt --check\n"
            "      - run: git diff origin/main -- '*.tf' '*.hcl' | python -m twocloud.gate\n"
            "      - uses: aquasecurity/trivy-action@0.28.0\n        with: { scan-type: config, exit-code: '1', severity: 'HIGH,CRITICAL' }\n"
            + "".join(jobs))


def pack(spec: dict) -> dict[str, str]:
    n = spec["name"]
    files = {"live/root.hcl": root_hcl()}
    for cloud in spec["clouds"]:
        for env in spec["envs"] or ["prod"]:
            files[f"live/{cloud}/{env}/{n}/terragrunt.hcl"] = leaf_hcl(spec, cloud, env)
        module = cloud_run_tf if cloud == "gcp" else fargate_tf
        files[f"modules/{cloud}-service/main.tf"] = module(spec)
    files["monitors/datadog.tf"] = datadog_tf(spec)
    files[".github/workflows/deploy.yml"] = pipeline_yaml(spec)
    return files
