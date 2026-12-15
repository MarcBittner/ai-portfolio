# Illustrative Terraform for the clip-ingest path: shown for review, never applied by this demo.
terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "regions" {
  type    = map(object({ residency = string }))
  default = {
    "us-east-1"      = { residency = "US" }
    "eu-west-1"      = { residency = "EU" }
    "ap-southeast-2" = { residency = "APAC" }
  }
}
variable "alarm_topic_arn" { type = string }

resource "aws_s3_bucket" "clips" {
  for_each = var.regions
  bucket   = "protex-demo-clips-${each.key}"
  tags     = { residency = each.value.residency, data = "synthetic" }
}

resource "aws_s3_bucket_lifecycle_configuration" "clips" {
  for_each = var.regions
  bucket   = aws_s3_bucket.clips[each.key].id
  rule {
    id     = "expire-clips"
    status = "Enabled"
    filter {}
    expiration { days = 30 }
  }
}

resource "aws_iam_role" "ingest" {
  name = "clip-ingest"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "lambda.amazonaws.com" } }]
  })
}

# One policy per region: the EU function can write only to the EU bucket.
data "aws_iam_policy_document" "write_own_region" {
  for_each = var.regions
  statement {
    actions   = ["s3:PutObject"]
    resources = ["${aws_s3_bucket.clips[each.key].arn}/*"]
  }
}

resource "aws_lambda_function" "ingest" {
  function_name = "clip-ingest"
  role          = aws_iam_role.ingest.arn
  runtime       = "python3.12"
  handler       = "ingest.handler"
  filename      = "build/ingest.zip"
  timeout       = 10
}

# Error-budget burn alarm: fast burn over 1 h pages; SLO 99% of signals within 2 s.
resource "aws_cloudwatch_metric_alarm" "fast_burn" {
  alarm_name          = "signal-latency-fast-burn"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 1
  threshold           = 14.4 * 0.01
  alarm_actions       = [var.alarm_topic_arn]
  metric_query {
    id          = "bad_ratio"
    expression  = "slow_signals / total_signals"
    return_data = true
  }
}
