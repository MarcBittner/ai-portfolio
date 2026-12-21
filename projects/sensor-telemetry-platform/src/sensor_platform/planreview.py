"""Policy-as-code review of a Terraform plan for the telemetry platform. Rules decide and quote the
evidence lines; a model may only explain what the rules found."""

from __future__ import annotations

import re
from typing import Any

HEADER = re.compile(r"^\s*#\s+(\S+)\s+(will be created|will be destroyed|must be replaced|"
                    r"will be updated in-place)")
SUMMARY = re.compile(r"Plan:\s*(\d+) to add,\s*(\d+) to change,\s*(\d+) to destroy")
STATEFUL = ("aws_timestreamwrite_table", "aws_timestreamwrite_database", "aws_s3_bucket",
            "aws_dynamodb_table", "aws_kinesis_stream")
RULES = {
    "unpinned_image": ("block", "A workload image is referenced by a mutable tag. Pin it by digest "
                                "(@sha256:...) from the signed build."),
    "skip_tests": ("block", "The release skips the test stage. Run unit and contract tests before "
                            "deploying."),
    "wildcard_iam": ("block", "An IAM policy grants wildcard actions or resources. Scope it to the "
                              "stream, database and queue ARNs."),
    "plaintext_secret": ("block", "A secret value is written in the plan and lands in state. Read it "
                                  "from Secrets Manager or SSM at runtime."),
    "stateful_replace": ("block", "A stateful resource would be destroyed. Data is lost on apply: pin "
                                  "the changed argument or migrate first."),
    "retention_unset": ("block", "A telemetry table or bucket has no retention limit. Set the "
                                 "retention tiers."),
    "no_alarm": ("block", "The release removes the alarm actions. Keep at least one alarm wired to "
                          "the on-call topic."),
    "public_bucket": ("block", "A bucket would be public. Grant a named role or serve through a "
                               "signed URL."),
    "bypass_window": ("approval", "The release bypasses the change window. Record a named approver "
                                  "before apply."),
}
IMAGE = re.compile(r'\bimage\w*\s*=\s*"([^"]+)"')
SKIP_TESTS = re.compile(r'\b(?:run_tests|test_stage)\s*=\s*(?:false|"skipped")|\bskip_tests\s*=\s*true\b|--no-tests')
WILDCARD = re.compile(r'"(?:Action|Resource)"\s*:\s*"\*"|(?:actions|resources|principal)\s*=\s*\[?[^\]]*"\*"')
SECRET_LITERAL = re.compile(r'\b(?:secret_value|api_key|password)\s*=\s*"[^"(]{4,}"', re.IGNORECASE)
RETENTION = re.compile(r'\bretention_(?:days|hours)\s*=\s*(?:0|-1)\b')
NO_ALARM = re.compile(r'\balarm_actions\s*=\s*\[\s*\]')
PUBLIC_BUCKET = re.compile(r'\bacl\s*=\s*"public-read(?:_write)?"')
BYPASS = re.compile(r'\b(?:manual_approval\s*=\s*false|change_window\s*=\s*"bypass")')


def _hit(rule: str, line: int, text: str, resource: str) -> dict[str, Any]:
    return {"rule": rule, "severity": RULES[rule][0], "line": line, "text": text.strip()[:160],
            "resource": resource, "fix": RULES[rule][1]}


def review(plan: str) -> dict[str, Any]:
    hits: list[dict[str, Any]] = []
    cur = action = ""
    for n, line in enumerate(plan.splitlines(), 1):
        h = HEADER.match(line)
        if h:
            cur, action = h.groups()
            if cur.startswith(STATEFUL) and action in ("must be replaced", "will be destroyed"):
                hits.append(_hit("stateful_replace", n, line, cur))
            continue
        if line.lstrip().startswith("#"):
            continue
        m = IMAGE.search(line)
        if m and "@sha256:" not in m.group(1):
            hits.append(_hit("unpinned_image", n, line, cur))
        if SKIP_TESTS.search(line):
            hits.append(_hit("skip_tests", n, line, cur))
        if WILDCARD.search(line):
            hits.append(_hit("wildcard_iam", n, line, cur))
        if SECRET_LITERAL.search(line):
            hits.append(_hit("plaintext_secret", n, line, cur))
        if RETENTION.search(line):
            hits.append(_hit("retention_unset", n, line, cur))
        if NO_ALARM.search(line):
            hits.append(_hit("no_alarm", n, line, cur))
        if PUBLIC_BUCKET.search(line):
            hits.append(_hit("public_bucket", n, line, cur))
        if BYPASS.search(line):
            hits.append(_hit("bypass_window", n, line, cur))
    seen: set[tuple[str, int]] = set()
    unique: list[dict[str, Any]] = []
    for h in hits:
        if (h["rule"], h["line"]) not in seen:
            seen.add((h["rule"], h["line"]))
            unique.append(h)
    s = SUMMARY.search(plan)
    add, chg, dest = (int(x) for x in s.groups()) if s else (0, 0, 0)
    sev = {r: RULES[r][0] for r in {h["rule"] for h in unique}}
    verdict = "block" if "block" in sev.values() else ("needs_approval" if sev else "pass")
    return {"verdict": verdict, "rules": sorted(sev), "findings": unique[:10],
            "plan": {"add": add, "change": chg, "destroy": dest}, "lines": len(plan.splitlines())}


SAMPLES: dict[str, dict[str, str]] = {
    "consumer-release-unsafe": {
        "title": "Ship the ingest consumer: tests skipped, image on :latest, wildcard IAM, no alarm",
        "plan": """Plan: 1 to add, 2 to change, 0 to destroy.

  # aws_lambda_function.ingest_consumer will be updated in-place
  ~ resource "aws_lambda_function" "ingest_consumer" {
      ~ image_uri     = "ghcr.io/example/telemetry-consumer:latest"
      + skip_tests    = true
      ~ alarm_actions = []
    }

  # aws_iam_role_policy.ingest_consumer will be updated in-place
  ~ resource "aws_iam_role_policy" "ingest_consumer" {
      ~ actions   = ["*"]
      ~ resources = ["*"]
    }

  # aws_timestreamwrite_table.telemetry will be created
  + resource "aws_timestreamwrite_table" "telemetry" {
      + table_name     = "telemetry"
      + retention_days = 0
      + kms_key_id     = "arn:aws:kms:us-east-1:111122223333:key/8f0a1b2c-3d4e-5f60-7a8b-9c0d1e2f3a4b"
    }
""",
    },
    "consumer-release-safe": {
        "title": "The same consumer release with guardrails met: digest, tests, scoped role, alarms",
        "plan": """Plan: 1 to add, 2 to change, 0 to destroy.

  # aws_lambda_function.ingest_consumer will be updated in-place
  ~ resource "aws_lambda_function" "ingest_consumer" {
      ~ image_uri     = "ghcr.io/example/telemetry-consumer@sha256:4f1c2a9d7e6b5c4a3f2e1d0c9b8a7f6e5d4c3b2a19080706f5e4d3c2b1a0f9e8d"
      + run_tests     = true
      + alarm_actions = ["arn:aws:sns:us-east-1:111122223333:telemetry-oncall"]
    }

  # aws_iam_role_policy.ingest_consumer will be updated in-place
  ~ resource "aws_iam_role_policy" "ingest_consumer" {
      ~ actions   = ["kinesis:GetRecords", "timestream:WriteRecords", "sqs:SendMessage"]
      ~ resources = ["arn:aws:kinesis:us-east-1:111122223333:stream/telemetry-ingest"]
    }

  # aws_timestreamwrite_table.telemetry will be created
  + resource "aws_timestreamwrite_table" "telemetry" {
      + table_name     = "telemetry"
      + retention_days = 400
      + kms_key_id     = "arn:aws:kms:us-east-1:111122223333:key/8f0a1b2c-3d4e-5f60-7a8b-9c0d1e2f3a4b"
    }
""",
    },
    "table-replace": {
        "title": "Change the telemetry table retention: forces replacement of a stateful resource",
        "plan": """Plan: 0 to add, 1 to change, 1 to destroy.

  # aws_timestreamwrite_table.telemetry must be replaced
  -/+ resource "aws_timestreamwrite_table" "telemetry" {
      ~ table_name     = "telemetry" -> "telemetry-v2" # forces replacement
      ~ retention_days = 400 -> 0
    }
""",
    },
    "archive-bypass": {
        "title": "Archive lifecycle change outside the change window",
        "plan": """Plan: 1 to add, 1 to change, 0 to destroy.

  # aws_s3_bucket.sensor_archive will be updated in-place
  ~ resource "aws_s3_bucket" "sensor_archive" {
      ~ manual_approval = false
      ~ lifecycle_rule {
          + transition { days = 90, storage_class = "GLACIER_IR" }
        }
    }

  # aws_s3_bucket_acl.sensor_archive will be created
  + resource "aws_s3_bucket_acl" "sensor_archive" {
      + acl = "public-read"
    }
""",
    },
}
