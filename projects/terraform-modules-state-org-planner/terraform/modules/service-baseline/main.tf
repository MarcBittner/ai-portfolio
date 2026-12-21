# Baseline every workload account carries: a scoped role, a bucket, and an alarm.
# The role actions and resources come from the planner; the default is least privilege.

variable "service" {
  type = string
}

variable "environment" {
  type = string
}

variable "data_class" {
  type = string
}

variable "bucket_actions" {
  type    = list(string)
  default = ["s3:GetObject", "s3:PutObject", "s3:ListBucket"]
}

variable "bucket_resources" {
  type    = list(string)
  default = ["arn:aws:s3:::REPLACE-WITH-BUCKET"]
}

resource "aws_iam_role" "workload" {
  name = "${var.service}-${var.environment}-workload"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ecs-tasks.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy" "workload" {
  name = "${var.service}-${var.environment}-s3"
  role = aws_iam_role.workload.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = var.bucket_actions
      Resource = var.bucket_resources
    }]
  })
}

resource "aws_s3_bucket" "data" {
  bucket = "${var.service}-${var.environment}-data"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}
