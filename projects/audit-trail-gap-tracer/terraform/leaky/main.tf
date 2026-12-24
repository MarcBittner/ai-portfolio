# Invented platform with audit logging that looks switched on and is not sound.
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "5.100.0"
    }
  }
}

provider "aws" {
  region                      = "us-east-1"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

provider "aws" {
  alias                       = "log_archive"
  profile                     = "log-archive" # credentials for the log archive account
  region                      = "us-east-1"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

provider "aws" {
  alias                       = "org_management"
  profile                     = "org-management" # service control policies live in the management account
  region                      = "us-east-1"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

locals {
  workload = "111111111111"
  archive  = "222222222222"
}

resource "aws_s3_bucket" "phi" {
  bucket = "example-patient-documents"
  tags   = { DataClass = "phi" }
}

resource "aws_kms_key" "archive" {
  provider    = aws.log_archive
  description = "CloudTrail objects"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "ArchiveAccountOwnsKey"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${local.archive}:root" }
        Action    = "kms:*"
        Resource  = "*"
      },
      {
        Sid       = "CloudTrailEncrypt"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = ["kms:GenerateDataKey*", "kms:DescribeKey"]
        Resource  = "*"
      }
    ]
  })
}

resource "aws_s3_bucket" "audit" {
  provider            = aws.log_archive
  bucket              = "example-audit-archive"
  object_lock_enabled = true
}

resource "aws_s3_bucket_versioning" "audit" {
  provider = aws.log_archive
  bucket   = aws_s3_bucket.audit.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_object_lock_configuration" "audit" {
  provider = aws.log_archive
  bucket   = aws_s3_bucket.audit.id
  rule {
    default_retention {
      mode = "GOVERNANCE"
      days = 365
    }
  }
}

resource "aws_s3_bucket_policy" "audit" {
  provider = aws.log_archive
  bucket   = aws_s3_bucket.audit.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "CloudTrailAclCheck"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:GetBucketAcl"
        Resource  = "arn:aws:s3:::example-audit-archive"
      },
      {
        Sid       = "CloudTrailWrite"
        Effect    = "Allow"
        Principal = { Service = "cloudtrail.amazonaws.com" }
        Action    = "s3:PutObject"
        Resource  = "arn:aws:s3:::example-audit-archive/*"
      },
      {
        Sid       = "WorkloadInvestigations"
        Effect    = "Allow"
        Principal = { AWS = "arn:aws:iam::${local.workload}:root" }
        Action    = "s3:*"
        Resource  = ["arn:aws:s3:::example-audit-archive", "arn:aws:s3:::example-audit-archive/*"]
      }
    ]
  })
}

resource "aws_cloudtrail" "main" {
  name                  = "platform-trail"
  s3_bucket_name        = aws_s3_bucket.audit.id
  kms_key_id            = aws_kms_key.archive.arn
  is_multi_region_trail = true
  depends_on            = [aws_s3_bucket_policy.audit]
}

resource "aws_eks_cluster" "prod" {
  name                      = "prod"
  role_arn                  = "arn:aws:iam::111111111111:role/eks-cluster"
  enabled_cluster_log_types = ["api", "authenticator"]
  vpc_config {
    subnet_ids = ["subnet-aaaa1111", "subnet-bbbb2222"]
  }
}

resource "aws_cloudwatch_log_group" "eks" {
  name              = "/aws/eks/prod/cluster"
  retention_in_days = 30
}

resource "aws_cloudwatch_log_group" "app" {
  name              = "/app/records-api/audit"
  retention_in_days = 14
  tags              = { AuditSource = "application" }
}

resource "aws_kms_key" "logs" {
  description = "Cluster and application audit objects"
}

resource "aws_s3_bucket" "platform_logs" {
  bucket = "example-platform-logs"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "platform_logs" {
  bucket = aws_s3_bucket.platform_logs.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.logs.arn
    }
  }
}

resource "aws_s3_bucket_lifecycle_configuration" "platform_logs" {
  bucket = aws_s3_bucket.platform_logs.id
  rule {
    id     = "cost"
    status = "Enabled"
    filter {}
    expiration {
      days = 90
    }
  }
}

resource "aws_kinesis_firehose_delivery_stream" "audit" {
  name        = "platform-audit"
  destination = "extended_s3"
  extended_s3_configuration {
    role_arn   = "arn:aws:iam::111111111111:role/firehose-delivery"
    bucket_arn = aws_s3_bucket.platform_logs.arn
  }
}

resource "aws_cloudwatch_log_subscription_filter" "eks" {
  name            = "eks-audit"
  log_group_name  = aws_cloudwatch_log_group.eks.name
  destination_arn = aws_kinesis_firehose_delivery_stream.audit.arn
  role_arn        = "arn:aws:iam::111111111111:role/logs-to-firehose"
  filter_pattern  = ""
}

resource "aws_cloudwatch_log_subscription_filter" "app" {
  name            = "app-audit"
  log_group_name  = aws_cloudwatch_log_group.app.name
  destination_arn = aws_kinesis_firehose_delivery_stream.audit.arn
  role_arn        = "arn:aws:iam::111111111111:role/logs-to-firehose"
  filter_pattern  = "{ $.level = \"WARN\" }"
}

resource "aws_iam_role" "platform_admin" {
  name = "platform-admin"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { AWS = "arn:aws:iam::111111111111:root" } }]
  })
}

resource "aws_iam_role_policy" "platform_admin" {
  name = "platform-admin"
  role = aws_iam_role.platform_admin.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "PlatformOperations"
      Effect   = "Allow"
      Action   = ["cloudtrail:*", "eks:*", "logs:*", "firehose:*", "s3:*", "kms:*"]
      Resource = "*"
    }]
  })
}

resource "aws_organizations_policy" "guard_trail" {
  provider = aws.org_management
  name     = "guard-trail"
  content = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "DenyTrailStop"
      Effect   = "Deny"
      Action   = ["cloudtrail:StopLogging", "cloudtrail:DeleteTrail"]
      Resource = "*"
    }]
  })
}

resource "aws_organizations_policy_attachment" "guard_trail" {
  provider  = aws.org_management
  policy_id = aws_organizations_policy.guard_trail.id
  target_id = local.workload
}
