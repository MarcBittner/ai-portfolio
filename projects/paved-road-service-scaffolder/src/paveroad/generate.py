"""Terraform, monitoring and CI text generated from a validated spec. Nothing here runs Terraform."""

from __future__ import annotations

import math

from .rules import derived_roles

PRICE = {"cloud_run_vcpu_idle_month": 6.2, "cloud_run_min_instance_month": 13.0, "cloudsql_small_month": 52.0,
         "cloudsql_ha_extra_month": 52.0, "pubsub_month": 2.0, "secret_month": 0.06, "bigquery_month": 8.0,
         "firestore_month": 5.0, "armor_lb_month": 22.0, "uptime_check_month": 0.3, "log_gib_month": 0.5}
PROD_MIN = 2
STAGING_MIN = 0


def _id(name: str) -> str:
    return name.replace("-", "_")


def main_tf(spec: dict) -> str:
    n, i = spec["name"], _id(spec["name"])
    labels = f'{{ team = "{spec["team"] or "unassigned"}", cost_center = "{spec["cost_center"] or "unassigned"}", service = "{n}" }}'
    out = [f'# generated for {n}; one module call per environment',
           f'locals {{ labels = {labels} }}', '',
           f'resource "google_service_account" "{i}" {{\n  account_id = "{n[:28]}"\n}}', '']
    for role in derived_roles(spec):
        rid = role.split("/")[1].replace(".", "_")
        out.append(f'resource "google_project_iam_member" "{i}_{rid}" {{\n  project = var.project_id\n  role    = "{role}"\n'
                   f'  member  = "serviceAccount:${{google_service_account.{i}.email}}"\n}}\n')
    for s in spec["secrets"]:
        out.append(f'data "google_secret_manager_secret" "{_id(s)}" {{\n  secret_id = "{s}"\n}}\n')
    env_blocks = "".join(
        f'      env {{\n        name = "{_id(s).upper()}"\n        value_source {{ secret_key_ref {{ secret = "{s}" version = "latest" }} }}\n      }}\n'
        for s in spec["secrets"])
    out.append(f'resource "google_cloud_run_v2_service" "{i}" {{\n  name     = "{n}"\n  location = var.region\n'
               f'  ingress  = "{_ingress(spec)}"\n  labels   = local.labels\n  template {{\n'
               f'    service_account = google_service_account.{i}.email\n'
               f'    scaling {{ min_instance_count = var.min_instances }}\n    containers {{\n      image = var.image\n{env_blocks}    }}\n  }}\n}}\n')
    for t in dict.fromkeys(spec["publishes"] + spec["subscribes"]):
        out.append(f'resource "google_pubsub_topic" "{_id(t)}" {{\n  name   = "{t}"\n  labels = local.labels\n}}\n')
    for t in spec["subscribes"]:
        dlq = f'{t}-dlq'
        if spec["dlq"]:
            out.append(f'resource "google_pubsub_topic" "{_id(dlq)}" {{\n  name   = "{dlq}"\n  labels = local.labels\n}}\n')
        dead = (f'  dead_letter_policy {{\n    dead_letter_topic     = google_pubsub_topic.{_id(dlq)}.id\n'
                f'    max_delivery_attempts = {spec["max_delivery_attempts"] or 5}\n  }}\n') if spec["dlq"] else ""
        out.append(f'resource "google_pubsub_subscription" "{i}_{_id(t)}" {{\n  name  = "{n}-{t}"\n  topic = google_pubsub_topic.{_id(t)}.id\n{dead}'
                   f'  retry_policy {{ minimum_backoff = "10s" }}\n}}\n')
    if spec["datastore"] == "cloudsql":
        out.append(f'resource "google_sql_database_instance" "{i}" {{\n  name             = "{n}-db"\n  database_version = "POSTGRES_15"\n'
                   f'  settings {{\n    tier                  = var.db_tier\n    availability_type     = var.db_availability\n'
                   f'    backup_configuration {{ enabled = true  point_in_time_recovery_enabled = true }}\n    user_labels           = local.labels\n  }}\n}}\n')
    if spec["audit_logs"] and spec["data_class"] == "financial":
        out.append(f'resource "google_logging_project_bucket_config" "{i}_audit" {{\n  project        = var.project_id\n  location       = "global"\n'
                   f'  bucket_id      = "{n}-audit"\n  retention_days = {spec["retention_years"] * 365}\n}}\n\n'
                   f'resource "google_logging_project_sink" "{i}_audit" {{\n  name        = "{n}-audit"\n'
                   f'  destination = "logging.googleapis.com/${{google_logging_project_bucket_config.{i}_audit.id}}"\n'
                   f'  filter      = "logName:\\"cloudaudit.googleapis.com%2Fdata_access\\" AND resource.labels.service_name=\\"{n}\\""\n}}\n')
    if spec["ingress"] in ("lb-armor",):
        out.append(f'resource "google_compute_security_policy" "{i}" {{\n  name = "{n}-edge"\n  rule {{\n    action   = "allow"\n    priority = 1000\n'
                   f'    match {{ versioned_expr = "SRC_IPS_V1" config {{ src_ip_ranges = var.partner_cidrs }} }}\n  }}\n}}\n')
    return "\n".join(out)


def _ingress(spec: dict) -> str:
    return {"internal": "INGRESS_TRAFFIC_INTERNAL_ONLY", "lb-armor": "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER",
            "public": "INGRESS_TRAFFIC_ALL"}[spec["ingress"]]


def monitoring_tf(spec: dict) -> str:
    n, i = spec["name"], _id(spec["name"])
    slo = spec["slo_target"] or 99.0
    out = [f'resource "google_monitoring_custom_service" "{i}" {{\n  service_id   = "{n}"\n  display_name = "{n}"\n}}\n',
           f'resource "google_monitoring_slo" "{i}" {{\n  service      = google_monitoring_custom_service.{i}.service_id\n'
           f'  display_name = "{slo}% availability"\n  goal         = {slo / 100:.4f}\n  rolling_period_days = 28\n'
           f'  request_based_sli {{ good_total_ratio {{ good_service_filter = "metric.type=\\"run.googleapis.com/request_count\\" metric.labels.response_code_class!=\\"5xx\\"" }} }}\n}}\n']
    for window, burn in (("1h", 14.4), ("6h", 6.0)):
        out.append(f'resource "google_monitoring_alert_policy" "{i}_burn_{window}" {{\n  display_name = "{n} error budget burn {window}"\n'
                   f'  conditions {{ condition_threshold {{ filter = "select_slo_burn_rate(\\"${{google_monitoring_slo.{i}.name}}\\", \\"{window}\\")" '
                   f'comparison = "COMPARISON_GT" threshold_value = {burn} duration = "0s" }} }}\n}}\n')
    if spec["synthetic_check"]:
        out.append(f'resource "google_monitoring_uptime_check_config" "{i}" {{\n  display_name = "{n} health"\n  period = "60s"\n  timeout = "10s"\n'
                   f'  http_check {{ path = "/health" use_ssl = true }}\n}}\n')
    if spec["subscribes"] and spec["dlq"]:
        for t in spec["subscribes"]:
            out.append(f'resource "google_monitoring_alert_policy" "{i}_{_id(t)}_dlq" {{\n  display_name = "{n} dead-letter backlog ({t})"\n'
                       f'  conditions {{ condition_threshold {{ filter = "metric.type=\\"pubsub.googleapis.com/subscription/num_undelivered_messages\\" '
                       f'resource.labels.subscription_id=\\"{t}-dlq\\"" comparison = "COMPARISON_GT" threshold_value = 0 duration = "300s" }} }}\n}}\n')
    return "\n".join(out)


def ci_yaml(spec: dict) -> str:
    n = spec["name"]
    envs = spec["envs"] or ["staging", "prod"]
    jobs = []
    prev = None
    for e in envs:
        needs = f"    needs: {prev}\n" if prev else ""
        jobs.append(f'  apply-{e}:\n{needs}    environment: {e}\n    runs-on: ubuntu-latest\n    steps:\n'
                    f'      - uses: actions/checkout@v4\n      - uses: google-github-actions/auth@v2\n'
                    f'        with: {{ workload_identity_provider: ${{{{ vars.WIF_PROVIDER }}}}, service_account: ${{{{ vars.DEPLOY_SA_{e.upper()} }}}} }}\n'
                    f'      - run: terraform -chdir=envs/{e} init && terraform -chdir=envs/{e} apply -auto-approve\n')
        prev = f"apply-{e}"
    return (f'name: {n}\non:\n  pull_request:\n  push:\n    branches: [main]\npermissions: {{ id-token: write, contents: read }}\njobs:\n'
            f'  plan:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v4\n      - uses: hashicorp/setup-terraform@v3\n'
            f'      - run: terraform fmt -check -recursive && terraform validate\n      - run: terraform plan -out=tfplan\n'
            + "".join(jobs))


def cost(spec: dict) -> dict:
    lines = []
    for env, mins in (("staging", STAGING_MIN), ("prod", PROD_MIN)):
        if env not in (spec["envs"] or ["staging", "prod"]):
            continue
        parts = [("Cloud Run minimum instances", mins * PRICE["cloud_run_min_instance_month"])]
        if spec["datastore"] == "cloudsql":
            parts.append(("Cloud SQL", PRICE["cloudsql_small_month"] + (PRICE["cloudsql_ha_extra_month"] if env == "prod" else 0)))
        elif spec["datastore"]:
            parts.append((spec["datastore"], PRICE[f'{spec["datastore"]}_month']))
        topics = len(set(spec["publishes"] + spec["subscribes"])) + (len(spec["subscribes"]) if spec["dlq"] else 0)
        if topics:
            parts.append(("Pub/Sub topics", topics * PRICE["pubsub_month"]))
        if spec["secrets"]:
            parts.append(("Secret Manager", len(spec["secrets"]) * PRICE["secret_month"]))
        if spec["ingress"] == "lb-armor":
            parts.append(("Load balancer + Cloud Armor", PRICE["armor_lb_month"]))
        if spec["synthetic_check"]:
            parts.append(("Uptime check", PRICE["uptime_check_month"]))
        if spec["audit_logs"]:
            parts.append(("Audit log storage (about 5 GiB)", 5 * PRICE["log_gib_month"]))
        lines.append({"env": env, "items": [{"item": k, "usd": round(v, 2)} for k, v in parts],
                      "total_usd": round(math.fsum(v for _, v in parts), 2)})
    return {"environments": lines, "total_usd": round(math.fsum(e["total_usd"] for e in lines), 2),
            "note": "Illustrative list prices, not a quote."}


def pack(spec: dict) -> dict:
    return {"main.tf": main_tf(spec), "monitoring.tf": monitoring_tf(spec), ".github/workflows/deploy.yml": ci_yaml(spec)}
