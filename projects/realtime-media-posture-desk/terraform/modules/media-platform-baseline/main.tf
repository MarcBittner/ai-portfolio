resource "aws_kms_key" "media" {
  description         = "customer media, session data and provider secrets"
  enable_key_rotation = true
  tags                = var.tags
}

resource "aws_kms_key" "logs" {
  description         = "audit and transcript logs"
  enable_key_rotation = true
  tags                = var.tags
}

resource "aws_s3_bucket" "recordings" {
  for_each = var.tenants
  bucket   = "recordings-${each.key}"
  tags     = merge(var.tags, { tenant = each.key, data_class = "customer-media" })
}

resource "aws_s3_bucket_public_access_block" "recordings" {
  for_each                = aws_s3_bucket.recordings
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "recordings" {
  for_each = aws_s3_bucket.recordings
  bucket   = each.value.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.media.arn
    }
  }
}

resource "aws_s3_bucket_versioning" "recordings" {
  for_each = aws_s3_bucket.recordings
  bucket   = each.value.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_logging" "recordings" {
  for_each      = aws_s3_bucket.recordings
  bucket        = each.value.id
  target_bucket = aws_s3_bucket.access_logs.id
  target_prefix = "recordings/${each.key}/"
}

resource "aws_s3_bucket" "access_logs" {
  bucket = "access-logs"
  tags   = merge(var.tags, { data_class = "logs" })
}

resource "aws_cloudtrail" "main" {
  name                       = "main"
  s3_bucket_name             = aws_s3_bucket.access_logs.id
  is_multi_region_trail      = true
  enable_log_file_validation = true
  kms_key_id                 = aws_kms_key.logs.arn
}

data "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_security_group" "media_udp" {
  name   = "media-udp"
  vpc_id = data.aws_vpc.this.id

  ingress {
    from_port   = 50000
    to_port     = 60000
    protocol    = "udp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 7881
    to_port     = 7881
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "sessions_db" {
  name   = "sessions-db"
  vpc_id = data.aws_vpc.this.id

  ingress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }
}

resource "aws_eks_cluster" "media" {
  for_each = var.clusters
  name     = "media-${each.key}"
  role_arn = each.value.role_arn

  vpc_config {
    subnet_ids             = each.value.subnet_ids
    endpoint_public_access = true
    public_access_cidrs    = [var.corp_cidr]
  }

  encryption_config {
    resources = ["secrets"]

    provider {
      key_arn = aws_kms_key.media.arn
    }
  }

  enabled_cluster_log_types = ["api", "audit", "authenticator"]
  tags                      = var.tags
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession"]

    principals {
      type        = "Service"
      identifiers = ["eks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "agent_runtime" {
  name               = "agent-runtime"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "agent_runtime" {
  statement {
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = [for b in aws_s3_bucket.recordings : "${b.arn}/*"]

    condition {
      test     = "StringEquals"
      variable = "s3:ExistingObjectTag/tenant"
      values   = ["$${aws:PrincipalTag/tenant}"]
    }
  }
}

resource "aws_iam_role_policy" "agent_runtime" {
  name   = "agent-runtime-read"
  role   = aws_iam_role.agent_runtime.id
  policy = data.aws_iam_policy_document.agent_runtime.json
}

resource "aws_secretsmanager_secret" "llm_provider_key" {
  name       = "llm-provider-key"
  kms_key_id = aws_kms_key.media.arn
  tags       = var.tags
}

resource "aws_secretsmanager_secret_rotation" "llm_provider_key" {
  secret_id           = aws_secretsmanager_secret.llm_provider_key.id
  rotation_lambda_arn = var.rotation_lambda_arn

  rotation_rules {
    automatically_after_days = var.provider_key_rotation_days
  }
}

resource "aws_cloudwatch_log_group" "agent_transcripts" {
  name              = "/agents/transcripts"
  retention_in_days = var.transcript_retention_days
  kms_key_id        = aws_kms_key.logs.arn
}
