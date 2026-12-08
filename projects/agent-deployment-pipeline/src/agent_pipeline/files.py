"""Synthetic repository snapshot: the reference agent service as a template repo would ship it."""

from __future__ import annotations

import hashlib
import re

ACTIONS = [
    "actions/checkout",
    "aws-actions/configure-aws-credentials",
    "aws-actions/amazon-ecr-login",
    "aquasecurity/trivy-action",
    "opentofu/setup-opentofu",
]
WORKSPACES = ["dev", "staging", "prod"]
MODEL_ARN = "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-haiku-20240307-v1:0"
OTHER_MODEL_ARN = "arn:aws:bedrock:us-east-1::foundation-model/anthropic.claude-3-5-sonnet-20240620-v1:0"
DIGEST = "sha256:" + hashlib.sha256(b"agent-image").hexdigest()
REGISTRY_SOURCE = "app.scalr.io/example-org/agent-service/aws"


def action_sha(action: str) -> str:
    return hashlib.sha1(action.encode()).hexdigest()


_MAIN_TF = '''terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

resource "aws_kms_key" "agent" {
  description         = "agent service data key"
  enable_key_rotation = true
}

resource "aws_ecr_repository" "agent" {
  name                 = var.name
  image_tag_mutability = "IMMUTABLE"

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_s3_bucket" "docs" {
  bucket = "${var.name}-docs"
}

resource "aws_s3_bucket_public_access_block" "docs" {
  bucket                  = aws_s3_bucket.docs.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "docs" {
  bucket = aws_s3_bucket.docs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.agent.arn
    }
  }
}

resource "aws_iam_role" "runtime" {
  name               = "${var.name}-runtime"
  assume_role_policy = var.trust_policy_json
}

resource "aws_iam_role_policy" "runtime" {
  role = aws_iam_role.runtime.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["bedrock:InvokeModel"], Resource = [var.model_arn] },
      { Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${aws_s3_bucket.docs.arn}/*"] }
    ]
  })
}

resource "aws_cloudwatch_log_group" "agent" {
  name              = "/agent/${var.name}"
  retention_in_days = 30
  kms_key_id        = aws_kms_key.agent.arn
}

resource "aws_cloudwatch_metric_alarm" "errors" {
  alarm_name    = "${var.name}-5xx"
  metric_name   = "5XXError"
  alarm_actions = [var.alarm_topic_arn]
}

resource "aws_cloudwatch_metric_alarm" "latency" {
  alarm_name    = "${var.name}-latency"
  metric_name   = "Latency"
  alarm_actions = [var.alarm_topic_arn]
}

resource "aws_cloudwatch_metric_alarm" "tokens" {
  alarm_name    = "${var.name}-output-tokens"
  metric_name   = "OutputTokenCount"
  alarm_actions = [var.alarm_topic_arn]
}
'''

_VARIABLES_TF = '''variable "name" {
  type        = string
  description = "Service name; prefixes every resource."
}

variable "model_arn" {
  type        = string
  description = "The one Bedrock model the runtime role may invoke."
}

variable "alarm_topic_arn" {
  type        = string
  description = "SNS topic that receives the three alarms."
}

variable "trust_policy_json" {
  type        = string
  description = "Assume-role policy for the agent runtime."
}
'''

_ENV_TF = '''module "agent" {
  source  = "REGISTRY"
  version = "1.4.2"

  name              = "agent-WS"
  model_arn         = "MODEL"
  alarm_topic_arn   = "arn:aws:sns:us-east-1:111111111111:ops-WS"
  trust_policy_json = file("${path.module}/trust.json")
}
'''

_WORKFLOW = '''name: deploy-agent
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read
  id-token: write

env:
  AWS_REGION: us-east-1
  IMAGE_REPO: agent

jobs:
  build:
    runs-on: ubuntu-latest
    outputs:
      digest: ${{ steps.push.outputs.digest }}
    steps:
      - uses: actions/checkout@<<sha:actions/checkout>>
      - name: configure aws
        uses: aws-actions/configure-aws-credentials@<<sha:aws-actions/configure-aws-credentials>>
        with:
          role-to-assume: ${{ vars.AWS_DEPLOY_ROLE_ARN }}
          aws-region: ${{ env.AWS_REGION }}
      - uses: aws-actions/amazon-ecr-login@<<sha:aws-actions/amazon-ecr-login>>
      - name: scan
        uses: aquasecurity/trivy-action@<<sha:aquasecurity/trivy-action>>
        with:
          scan-type: config
          scan-ref: modules
      - id: push
        name: build and push
        run: |
          docker build -t "$REGISTRY/$IMAGE_REPO:${{ github.sha }}" .
          docker push "$REGISTRY/$IMAGE_REPO:${{ github.sha }}"
      - name: sign
        run: cosign sign --yes "$REGISTRY/$IMAGE_REPO@${{ steps.push.outputs.digest }}"
  plan:
    needs: build
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<<sha:actions/checkout>>
      - uses: opentofu/setup-opentofu@<<sha:opentofu/setup-opentofu>>
      - run: tofu init && tofu plan -out=tfplan
  apply:
    needs: plan
    if: github.ref == 'refs/heads/main'
    environment: production
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<<sha:actions/checkout>>
      - uses: opentofu/setup-opentofu@<<sha:opentofu/setup-opentofu>>
      - run: tofu init && tofu apply tfplan
'''

_AUTH = '''import jwt
from jwt import PyJWKClient

ISSUER = "https://example.okta.com/oauth2/default"
AUDIENCE = "api://agent-app"
JWKS = PyJWKClient(ISSUER + "/v1/keys", cache_keys=True)


def verify(token: str) -> dict:
    key = JWKS.get_signing_key_from_jwt(token).key
    return jwt.decode(
        token,
        key,
        algorithms=["RS256"],
        audience=AUDIENCE,
        issuer=ISSUER,
        leeway=30,
        options={"require": ["exp", "iat", "sub"]},
    )
'''

_AGENT = f'''runtime: agentcore
image: 111111111111.dkr.ecr.us-east-1.amazonaws.com/agent@{DIGEST}
model_arn: {MODEL_ARN}
guardrail:
  id: gr-0a1b2c3d4e
  version: "3"
observability:
  otel: true
  log_group: /agent/agent-prod
memory:
  session_ttl_seconds: 900
'''

RUNBOOK = '''# Runbook: reference agent service

## On-call
Page the platform rota; the three alarms (5xx, latency, output tokens) land on the ops topic.

## Rollback
Re-run the deploy workflow for the previous signed image digest; the apply step waits for approval.

## Approvals
Production applies need a reviewer from CODEOWNERS on the `production` environment.
'''

STUBS = {
    "README.md": "# Reference agent service\n\nStreamlit front end and an agent runtime, deployed through the pipeline in `.github/workflows`.\n",
    "CODEOWNERS": "/modules/ @platform-team\n/.github/ @platform-team @security-team\n",
    "VERSION": "1.4.2\n",
    "CHANGELOG.md": "# Changelog\n\n## 1.4.2\n- Pin the runtime role to one model.\n\n## 1.4.1\n- Add output-token alarm.\n",
    "docs/runbook.md": RUNBOOK,
}


def _env(ws: str) -> str:
    return _ENV_TF.replace("REGISTRY", REGISTRY_SOURCE).replace("WS", ws).replace("MODEL", MODEL_ARN)


def clean_repo() -> dict[str, str]:
    files = dict(STUBS)
    files["modules/agent_service/main.tf"] = _MAIN_TF
    files["modules/agent_service/variables.tf"] = _VARIABLES_TF
    for ws in WORKSPACES:
        files[f"environments/{ws}/main.tf"] = _env(ws)
    files[".github/workflows/deploy.yml"] = re.sub(
        r"<<sha:([^>]+)>>", lambda m: action_sha(m.group(1)), _WORKFLOW
    )
    files["app/auth.py"] = _AUTH
    files["app/agent.yaml"] = _AGENT
    return files
