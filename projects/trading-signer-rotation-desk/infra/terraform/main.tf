terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "private_subnet_ids" { type = list(string) }
variable "cluster_role_arn" { type = string }

resource "aws_kms_key" "cluster_secrets" {
  description         = "envelope encryption for Kubernetes secrets"
  enable_key_rotation = true
}

# Asymmetric keys cannot auto-rotate: a new version is a new key and a signer-set change.
resource "aws_kms_key" "signing" {
  description              = "withdrawal signer v1"
  key_usage                = "SIGN_VERIFY"
  customer_master_key_spec = "ECC_SECG_P256K1"
  deletion_window_in_days  = 30
}

resource "aws_eks_cluster" "trading" {
  name     = "trading"
  role_arn = var.cluster_role_arn

  vpc_config {
    subnet_ids              = var.private_subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = false
  }

  encryption_config {
    provider { key_arn = aws_kms_key.cluster_secrets.arn }
    resources = ["secrets"]
  }

  enabled_cluster_log_types = ["api", "audit", "authenticator"]
}

data "aws_iam_policy_document" "signer" {
  statement {
    actions   = ["kms:Sign", "kms:GetPublicKey"]
    resources = [aws_kms_key.signing.arn]
  }
  statement {
    actions   = ["secretsmanager:GetSecretValue"]
    resources = [aws_secretsmanager_secret.exchange_api.arn]
  }
}

data "aws_iam_policy_document" "signer_trust" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession"]
    principals {
      type        = "Service"
      identifiers = ["pods.eks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "signer" {
  name               = "trading-api-signer"
  assume_role_policy = data.aws_iam_policy_document.signer_trust.json
}

resource "aws_iam_role_policy" "signer" {
  role   = aws_iam_role.signer.id
  policy = data.aws_iam_policy_document.signer.json
}

resource "aws_eks_pod_identity_association" "signer" {
  cluster_name    = aws_eks_cluster.trading.name
  namespace       = "trading"
  service_account = "signer"
  role_arn        = aws_iam_role.signer.arn
}

resource "aws_secretsmanager_secret" "exchange_api" {
  name = "trading/exchange-api"
}

resource "aws_cloudwatch_log_metric_filter" "unexpected_sign" {
  name           = "unexpected-kms-sign"
  log_group_name = "cloudtrail"
  pattern        = "{ ($.eventName = Sign) && ($.userIdentity.arn != \"*trading-api-signer*\") }"
  metric_transformation {
    name      = "UnexpectedSign"
    namespace = "trading/security"
    value     = "1"
  }
}

resource "aws_cloudwatch_metric_alarm" "unexpected_sign" {
  alarm_name          = "unexpected-kms-sign"
  namespace           = "trading/security"
  metric_name         = "UnexpectedSign"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 0
  comparison_operator = "GreaterThanThreshold"
}
