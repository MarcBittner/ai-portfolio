resource "aws_kms_key" "students" {
  description         = "student data"
  enable_key_rotation = true
  tags                = var.tags
}

resource "aws_kms_key" "logs" {
  description         = "audit and prompt logs"
  enable_key_rotation = true
  tags                = var.tags
}

resource "aws_s3_bucket" "records" {
  for_each = var.districts
  bucket   = "records-${each.key}"
  tags     = merge(var.tags, { district = each.key, data_class = "student-pii" })
}

resource "aws_s3_bucket_public_access_block" "records" {
  for_each                = aws_s3_bucket.records
  bucket                  = each.value.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "records" {
  for_each = aws_s3_bucket.records
  bucket   = each.value.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.students.arn
    }
  }
}

resource "aws_s3_bucket_versioning" "records" {
  for_each = aws_s3_bucket.records
  bucket   = each.value.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_logging" "records" {
  for_each      = aws_s3_bucket.records
  bucket        = each.value.id
  target_bucket = aws_s3_bucket.access_logs.id
  target_prefix = "records/${each.key}/"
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

resource "aws_security_group" "insights_db" {
  name   = "insights-db"
  vpc_id = data.aws_vpc.this.id

  ingress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [var.vpc_cidr]
  }
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "assistant" {
  name               = "assistant"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "assistant" {
  statement {
    effect    = "Allow"
    actions   = ["s3:GetObject"]
    resources = [for b in aws_s3_bucket.records : "${b.arn}/*"]

    condition {
      test     = "StringEquals"
      variable = "s3:ExistingObjectTag/district"
      values   = ["$${aws:PrincipalTag/district}"]
    }
  }
}

resource "aws_iam_role_policy" "assistant" {
  name   = "assistant-read"
  role   = aws_iam_role.assistant.id
  policy = data.aws_iam_policy_document.assistant.json
}

resource "aws_cloudwatch_log_group" "assistant_prompts" {
  name              = "/assistant/prompts"
  retention_in_days = var.prompt_log_retention_days
  kms_key_id        = aws_kms_key.logs.arn
}
