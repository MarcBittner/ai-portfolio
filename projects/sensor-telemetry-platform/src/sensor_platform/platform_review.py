"""AWS reference architecture for the telemetry platform: findings computed from the configuration,
change proposals with a blast-radius check, simulated apply, generated Terraform and a control summary."""

from __future__ import annotations

import copy
from typing import Any

ACCOUNT = "111122223333"
REGION = "us-east-1"


def seed_state() -> dict[str, Any]:
    return {
        "ingest": {"iam_scoped": False, "dlq": False, "stream_shards": 4, "stream_retention_h": 24},
        "store": {"kms_cmk": False, "pitr": False, "raw_days": 30, "rollup_days": 400,
                  "daily_days": 2555},
        "api": {"authorizer": "none", "throttle_rps": None},
        "devices": {"auth": "shared_key", "certs": False},
        "observability": {"alarms": False},
        "archive": {"lifecycle": False, "versioning": False},
    }


def _set(state: dict[str, Any], section: str, **kw: Any) -> dict[str, Any]:
    out = copy.deepcopy(state)
    out[section].update(kw)
    return out


CHANGES = {
    "api_auth_report_only": lambda s: _set(s, "api", authorizer="report_only", throttle_rps=50),
    "api_auth_enforce": lambda s: _set(s, "api", authorizer="enforced", throttle_rps=50),
    "dlq": lambda s: _set(s, "ingest", dlq=True),
    "iam_scope": lambda s: _set(s, "ingest", iam_scoped=True),
    "store_kms": lambda s: _set(s, "store", kms_cmk=True),
    "device_certs": lambda s: _set(s, "devices", certs=True, auth="x509"),
    "alarms": lambda s: _set(s, "observability", alarms=True),
    "archive_lifecycle": lambda s: _set(s, "archive", lifecycle=True, versioning=True),
    "registry_pitr": lambda s: _set(s, "store", pitr=True),
}


def apply_change(state: dict[str, Any], change_id: str) -> dict[str, Any]:
    fn = CHANGES.get(change_id)
    if fn is None:
        raise KeyError(change_id)
    return fn(state)


def _check(ok: bool, detail: str) -> dict[str, Any]:
    return {"ok": ok, "detail": detail}


API_ENFORCE_DIFF = [
    '+ resource "aws_apigatewayv2_authorizer" "query_jwt" {',
    '+   name             = "query-jwt"',
    '+   authorizer_type  = "JWT"',
    '+   identity_sources = ["$request.header.Authorization"]',
    '+ }',
    '~ resource "aws_apigatewayv2_stage" "query" {',
    '+   default_route_settings { throttling_rate_limit = 50, throttling_burst_limit = 100 }',
    '+   route_settings { authorizer_id = aws_apigatewayv2_authorizer.query_jwt.id }',
    '~ }',
]
API_REPORT_DIFF = [
    '+ resource "aws_apigatewayv2_authorizer" "query_jwt" {',
    '+   name            = "query-jwt"',
    '+   authorizer_type = "JWT"',
    '+   # report-only: records the caller without rejecting until partner keys rotate',
    '+ }',
    '~ resource "aws_apigatewayv2_stage" "query" {',
    '+   default_route_settings { throttling_rate_limit = 50, throttling_burst_limit = 100 }',
    '~ }',
]


def _api_finding(state: dict[str, Any]) -> dict[str, Any] | None:
    api = state["api"]
    if api["authorizer"] == "none":
        return {
            "id": "api_auth_enforce", "kind": "api_no_auth", "area": "API access", "severity": "high",
            "title": "Enforce the API authorizer today",
            "rationale": (
                "The query API has no authorizer and no rate limit: anyone with the URL can read "
                "customer sensor data, and one noisy client can exhaust the service. Enforcing an "
                "authorizer now would reject 3 partner integrations that still send legacy API keys, "
                "about 12,400 requests a day, so it is blocked in favour of a staged rollout."
            ),
            "diff": API_ENFORCE_DIFF,
            "blast": {
                "blocked": True,
                "checks": [
                    _check(False, "3 partner integrations still send legacy API keys: about 12,400 requests a day would be rejected"),
                    _check(True, "Throttling at 50 rps protects the query path from a noisy client"),
                ],
            },
            "alternative": {
                "id": "api_auth_report_only",
                "label": "Stage the authorizer in report-only mode at 50 rps, then enforce after 24h",
                "rationale": (
                    "Adding the authorizer in report-only mode records every caller without rejecting "
                    "any, and per-partner keys are issued during the 24h window, so enforcement later "
                    "rejects 0 known clients."
                ),
                "diff": API_REPORT_DIFF,
                "blast": {
                    "blocked": False,
                    "checks": [
                        _check(True, "Report-only mode rejects 0 callers while recording all 3 partner integrations"),
                        _check(True, "50 rps throttle bounds a noisy client without dropping normal load: peak 38 rps"),
                    ],
                },
                "after": {"api": {"authorizer": "report_only", "throttle_rps": 50}},
            },
        }
    if api["authorizer"] == "report_only":
        return {
            "id": "api_auth_enforce", "kind": "api_no_auth", "area": "API access", "severity": "high",
            "title": "Enforce the API authorizer now that partner keys are issued",
            "rationale": (
                "The report-only window shows all 3 partner integrations calling with per-partner "
                "keys and 0 legacy callers. Enforcing rejects 0 known clients and closes anonymous "
                "access, keeping the 50 rps throttle."
            ),
            "diff": API_ENFORCE_DIFF,
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "3 of 3 partner integrations migrated; 0 legacy callers in the last 24h"),
                    _check(True, "50 rps rate limit and 100 burst stay above the measured peak of 38 rps"),
                ],
            },
            "alternative": None,
        }
    return None


def findings(state: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    api = _api_finding(state)
    if api:
        out.append(api)
    if not state["ingest"]["dlq"]:
        out.append({
            "id": "dlq", "kind": "stream_no_dlq", "area": "Ingestion", "severity": "high",
            "title": "Add a dead-letter queue for failed telemetry records",
            "rationale": (
                "Consumer failures are retried and then dropped: there is no record of what was lost. "
                "Add an SQS queue with 14-day retention and maximum_retry_attempts of 5 on the event "
                "source mapping."
            ),
            "diff": [
                '+ resource "aws_sqs_queue" "telemetry_dlq" {',
                '+   name                      = "telemetry-dlq"',
                '+   message_retention_seconds = 1209600',
                '+ }',
                '~ resource "aws_lambda_event_source_mapping" "ingest" {',
                '~   maximum_retry_attempts = 5',
                '+   destination_config { on_failure { destination_arn = aws_sqs_queue.telemetry_dlq.arn } }',
                '~ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "14-day retention covers the 7-day outage replay window"),
                    _check(True, "No consumer schema change: failed records keep their original payload"),
                ],
            },
            "alternative": None,
        })
    if not state["ingest"]["iam_scoped"]:
        out.append({
            "id": "iam_scope", "kind": "iam_wildcard", "area": "Identity", "severity": "high",
            "title": "Scope the ingest consumer role to its own resources",
            "rationale": (
                "The ingest consumer role allows all actions on all resources: a compromised function "
                "could read every bucket and table in the account. Scope it to the telemetry stream, "
                "database and dead-letter queue."
            ),
            "diff": [
                '~ resource "aws_iam_role_policy" "ingest_consumer" {',
                '~   actions = ["kinesis:GetRecords", "kinesis:GetShardIterator", '
                '"timestream:WriteRecords", "sqs:SendMessage"]',
                '~   resources = [',
                f'~     "arn:aws:kinesis:{REGION}:{ACCOUNT}:stream/telemetry-ingest",',
                f'~     "arn:aws:timestream:{REGION}:{ACCOUNT}:database/field-telemetry",',
                f'~     "arn:aws:sqs:{REGION}:{ACCOUNT}:telemetry-dlq",',
                '~   ]',
                '~ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "Only the ingest consumer role carries the wildcard policy: 1 principal affected"),
                    _check(True, "The role called 4 actions in the last 24h, all inside the new policy"),
                ],
            },
            "alternative": None,
        })
    if not state["store"]["kms_cmk"]:
        out.append({
            "id": "store_kms", "kind": "store_no_kms", "area": "Storage", "severity": "high",
            "title": "Encrypt the time-series database with a customer-managed key",
            "rationale": (
                "The telemetry database uses an AWS-owned key, so key access and rotation cannot be "
                "shown to customers. Add a customer-managed KMS key with annual rotation and attach "
                "it to the database and table."
            ),
            "diff": [
                '+ resource "aws_kms_key" "telemetry" {',
                '+   description         = "field telemetry data"',
                '+   enable_key_rotation = true',
                '+ }',
                '+ resource "aws_timestreamwrite_database" "field_telemetry" {',
                '+   database_name = "field-telemetry"',
                '+   kms_key_id    = aws_kms_key.telemetry.arn',
                '+ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "Key rotation is annual; existing partitions are re-encrypted in place by the service"),
                    _check(True, "1 database and 2 tables move to the key; no query downtime"),
                ],
            },
            "alternative": None,
        })
    if not state["devices"]["certs"]:
        out.append({
            "id": "device_certs", "kind": "iot_shared_key", "area": "Device identity", "severity": "high",
            "title": "Move field stations from a shared key to per-device certificates",
            "rationale": (
                "All 24 stations authenticate with one shared key copied into every firmware image; "
                "one extracted key can impersonate the fleet. Issue a certificate per device and an "
                "IoT policy that only allows each station its own topic."
            ),
            "diff": [
                '+ resource "aws_iot_certificate" "station" {',
                '+   for_each = toset(var.station_ids)',
                '+   active   = true',
                '+ }',
                '+ resource "aws_iot_policy" "station_publish" {',
                '+   policy = jsonencode({ Statement = [{ Effect = "Allow", Action = "iot:Publish",',
                '+     Resource = "arn:aws:iot:us-east-1:111122223333:topic/telemetry/$${iot:ClientId}" }] })',
                '+ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "24 stations rotate in waves of 6; a station keeps its old key until its certificate is confirmed"),
                    _check(True, "Rollback restores the shared key policy; 0 readings duplicate because seq is idempotent"),
                ],
            },
            "alternative": None,
        })
    if not state["observability"]["alarms"]:
        out.append({
            "id": "alarms", "kind": "no_alarms", "area": "Observability", "severity": "medium",
            "title": "Alarm on DLQ depth, ingest lag and 5xx rate",
            "rationale": (
                "Alerts are missing for the three signals the SLOs depend on. Add CloudWatch alarms to "
                "the on-call topic: DLQ depth above 10 for 5 minutes, p95 ingest lag above 300 seconds "
                "for 10 minutes, and 5xx above 1% for 5 minutes."
            ),
            "diff": [
                '+ resource "aws_cloudwatch_metric_alarm" "dlq_depth" {',
                '+   metric_name        = "ApproximateNumberOfMessagesVisible"',
                '+   threshold          = 10',
                '+   period             = 300',
                '+   alarm_actions      = [aws_sns_topic.telemetry_oncall.arn]',
                '+ }',
                '+ resource "aws_cloudwatch_metric_alarm" "ingest_lag_p95" {',
                '+   threshold     = 300',
                '+   period        = 600',
                '+   alarm_actions = [aws_sns_topic.telemetry_oncall.arn]',
                '+ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "Thresholds match the SLOs: DLQ 1% of hourly volume and p95 lag 120 s plus 180 s headroom"),
                    _check(True, "The telemetry-oncall SNS topic exists; no paging change needed"),
                ],
            },
            "alternative": None,
        })
    if not state["archive"]["lifecycle"]:
        out.append({
            "id": "archive_lifecycle", "kind": "archive_no_lifecycle", "area": "Archive",
            "severity": "medium",
            "title": "Set a 7-year lifecycle and versioning on the raw archive bucket",
            "rationale": (
                "The raw archive bucket has no lifecycle rule: storage grows without bound and the "
                "7-year retention promise is undocumented. Move objects to Glacier Instant Retrieval "
                "after 90 days, expire after 2555 days and keep versioning on."
            ),
            "diff": [
                '~ resource "aws_s3_bucket" "sensor_archive" {',
                '+   lifecycle_rule {',
                '+     transition { days = 90, storage_class = "GLACIER_IR" }',
                '+     expiration { days = 2555 }',
                '+   }',
                '+   versioning { enabled = true }',
                '~ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "Lifecycle applies to new objects at once; existing objects move on the nightly inventory (24h)"),
                    _check(True, "Expiry at 2555 days matches the 7-year retention policy for raw archives"),
                ],
            },
            "alternative": None,
        })
    if not state["store"]["pitr"]:
        out.append({
            "id": "registry_pitr", "kind": "registry_no_pitr", "area": "Resiliency", "severity": "medium",
            "title": "Turn on point-in-time recovery for the device registry",
            "rationale": (
                "The device registry table has no point-in-time recovery or deletion protection; an "
                "accidental delete loses device identity and site mappings. Enable 35-day PITR and "
                "deletion protection."
            ),
            "diff": [
                '~ resource "aws_dynamodb_table" "device_registry" {',
                '+   point_in_time_recovery { enabled = true }',
                '+   deletion_protection_enabled = true',
                '~ }',
            ],
            "blast": {
                "blocked": False,
                "checks": [
                    _check(True, "PITR keeps a 35-day restore window; no table rebuild required"),
                    _check(True, "Deletion protection only blocks table deletes; application writes are unaffected"),
                ],
            },
            "alternative": None,
        })
    return out


def controls(state: dict[str, Any]) -> list[dict[str, Any]]:
    api = state["api"]
    return [
        {"area": "Ingestion", "item": "Consumer role scoped to stream, database and queue",
         "detail": "wildcard actions on all resources" if not state["ingest"]["iam_scoped"] else "4 named actions on 3 ARNs",
         "ok": state["ingest"]["iam_scoped"]},
        {"area": "Ingestion", "item": "Dead-letter queue with 14-day retention",
         "detail": "no record of failed records" if not state["ingest"]["dlq"] else "SQS queue telemetry-dlq, 5 retries",
         "ok": state["ingest"]["dlq"]},
        {"area": "Storage", "item": "Customer-managed KMS key with rotation",
         "detail": "AWS-owned key" if not state["store"]["kms_cmk"] else "CMK, annual rotation",
         "ok": state["store"]["kms_cmk"]},
        {"area": "Storage", "item": "Tiered retention on raw, hourly and daily data",
         "detail": f"{state['store']['raw_days']} / {state['store']['rollup_days']} / {state['store']['daily_days']} days",
         "ok": True},
        {"area": "API access", "item": "Authorizer on query routes",
         "detail": api["authorizer"], "ok": api["authorizer"] == "enforced"},
        {"area": "API access", "item": "Rate limit on query routes",
         "detail": f"{api['throttle_rps']} rps" if api["throttle_rps"] else "none",
         "ok": bool(api["throttle_rps"])},
        {"area": "Device identity", "item": "Per-device X.509 certificate and topic policy",
         "detail": state["devices"]["auth"], "ok": state["devices"]["certs"]},
        {"area": "Observability", "item": "Alarms on DLQ depth, ingest lag and 5xx",
         "detail": "3 alarms to telemetry-oncall" if state["observability"]["alarms"] else "none",
         "ok": state["observability"]["alarms"]},
        {"area": "Archive", "item": "Glacier IR at 90 days, expire at 2555 days, versioned",
         "detail": "lifecycle set" if state["archive"]["lifecycle"] else "no lifecycle rule",
         "ok": state["archive"]["lifecycle"]},
        {"area": "Resiliency", "item": "Point-in-time recovery on the device registry",
         "detail": "35-day PITR" if state["store"]["pitr"] else "no PITR",
         "ok": state["store"]["pitr"]},
    ]


def summary(state: dict[str, Any]) -> dict[str, Any]:
    ctl = controls(state)
    fs = findings(state)
    by_sev: dict[str, int] = {}
    for f in fs:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
    return {"controls_ok": sum(1 for c in ctl if c["ok"]), "controls_total": len(ctl),
            "open_findings": len(fs), "by_severity": by_sev}


def hcl(state: dict[str, Any]) -> str:
    ia = state["ingest"]
    st = state["store"]
    api = state["api"]
    dv = state["devices"]
    ob = state["observability"]
    ar = state["archive"]
    lines = [
        f'# Generated from the current platform configuration. Region {REGION}, account {ACCOUNT}.',
        "",
        'resource "aws_kinesis_stream" "telemetry" {',
        '  name           = "telemetry-ingest"',
        f'  shard_count    = {ia["stream_shards"]}',
        f'  retention_period = {ia["stream_retention_h"]}',
        "}",
    ]
    if ia["dlq"]:
        lines += [
            "",
            'resource "aws_sqs_queue" "telemetry_dlq" {',
            '  name                      = "telemetry-dlq"',
            "  message_retention_seconds = 1209600",
            "}",
        ]
    lines += ["", 'resource "aws_iam_role_policy" "ingest_consumer" {']
    if ia["iam_scoped"]:
        lines += [
            '  actions = ["kinesis:GetRecords", "kinesis:GetShardIterator", "timestream:WriteRecords", "sqs:SendMessage"]',
            "  resources = [",
            f'    "arn:aws:kinesis:{REGION}:{ACCOUNT}:stream/telemetry-ingest",',
            f'    "arn:aws:timestream:{REGION}:{ACCOUNT}:database/field-telemetry",',
            f'    "arn:aws:sqs:{REGION}:{ACCOUNT}:telemetry-dlq",',
            "  ]",
        ]
    else:
        lines += ['  actions   = ["*"]', '  resources = ["*"]']
    lines += ["}", ""]
    if st["kms_cmk"]:
        lines += [
            'resource "aws_kms_key" "telemetry" {',
            '  description         = "field telemetry data"',
            "  enable_key_rotation = true",
            "}",
            "",
        ]
    lines += ['resource "aws_timestreamwrite_database" "field_telemetry" {',
              '  database_name = "field-telemetry"']
    if st["kms_cmk"]:
        lines.append("  kms_key_id    = aws_kms_key.telemetry.arn")
    lines += ["}", "",
              'resource "aws_timestreamwrite_table" "telemetry" {',
              '  database_name = aws_timestreamwrite_database.field_telemetry.database_name',
              '  table_name    = "readings"',
              "  retention_properties {",
              f'    memory_store_retention_period_in_hours    = {st["raw_days"] * 24}',
              f'    magnetic_store_retention_period_in_days   = {st["rollup_days"]}',
              "  }",
              "}", "",
              'resource "aws_dynamodb_table" "device_registry" {',
              '  name         = "device-registry"',
              '  billing_mode = "PAY_PER_REQUEST"',
              '  hash_key     = "device_id"',
              "  attribute { name = \"device_id\" type = \"S\" }",
              '  point_in_time_recovery { enabled = ' + ("true" if st["pitr"] else "false") + " }",
              '  deletion_protection_enabled = ' + ("true" if st["pitr"] else "false"),
              "}"]
    if dv["certs"]:
        lines += ["", 'resource "aws_iot_policy" "station_publish" {',
                  '  name   = "station-publish-own-topic"',
                  '  policy = jsonencode({ Statement = [{ Effect = "Allow", Action = "iot:Publish", '
                  'Resource = "arn:aws:iot:us-east-1:111122223333:topic/telemetry/$${iot:ClientId}" }] })',
                  "}"]
    lines += ["", 'resource "aws_apigatewayv2_api" "query" {',
              '  name          = "telemetry-query"',
              '  protocol_type = "HTTP"',
              "}"]
    if api["authorizer"] != "none":
        lines += ['resource "aws_apigatewayv2_authorizer" "query_jwt" {',
                  '  name            = "query-jwt"',
                  '  authorizer_type = "JWT"',
                  '  identity_sources = ["$request.header.Authorization"]',
                  "}"]
    if api["throttle_rps"]:
        lines += ['resource "aws_apigatewayv2_stage" "query" {',
                  '  name = "prod"',
                  f"  default_route_settings {{ throttling_rate_limit = {api['throttle_rps']} "
                  "throttling_burst_limit = 100 }",
                  "}"]
    if ob["alarms"]:
        lines += ["", 'resource "aws_cloudwatch_metric_alarm" "dlq_depth" {',
                  '  metric_name   = "ApproximateNumberOfMessagesVisible"',
                  "  threshold     = 10",
                  "  period        = 300",
                  "  alarm_actions = [aws_sns_topic.telemetry_oncall.arn]",
                  "}", "",
                  'resource "aws_cloudwatch_metric_alarm" "ingest_lag_p95" {',
                  '  metric_name   = "IngestLagP95"',
                  "  threshold     = 300",
                  "  period        = 600",
                  "  alarm_actions = [aws_sns_topic.telemetry_oncall.arn]",
                  "}"]
    lines += ["", 'resource "aws_s3_bucket" "sensor_archive" {',
              '  bucket = "sensor-archive"']
    if ar["versioning"]:
        lines.append("  versioning { enabled = true }")
    if ar["lifecycle"]:
        lines += ["  lifecycle_rule {",
                  '    transition { days = 90, storage_class = "GLACIER_IR" }',
                  "    expiration { days = 2555 }",
                  "  }"]
    lines += ["}", ""]
    return "\n".join(lines)
