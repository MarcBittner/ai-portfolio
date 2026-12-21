# Remote state bucket for one workload account: versioning, Block Public Access and a
# customer-managed KMS key. The bucket lives in the account that owns the resources.

variable "bucket" {
  type = string
}

variable "region" {
  type = string
}

variable "kms_key_arn" {
  type    = string
  default = ""
}

variable "versioning" {
  type    = bool
  default = true
}

variable "block_public" {
  type    = bool
  default = true
}

resource "aws_s3_bucket" "state" {
  bucket = var.bucket
  tags = {
    ManagedBy = "terraform"
    Purpose   = "terraform-state"
  }
}

resource "aws_s3_bucket_versioning" "state" {
  count  = var.versioning ? 1 : 0
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  count                   = var.block_public ? 1 : 0
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  count  = var.kms_key_arn != "" ? 1 : 0
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
  }
}

resource "aws_kms_key" "state" {
  count               = var.kms_key_arn != "" ? 1 : 0
  description         = "Terraform state encryption for ${var.bucket}"
  enable_key_rotation = true
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "StateRolesOnly"
      Effect    = "Allow"
      Principal = { AWS = "arn:aws:iam::${data.aws_caller_identity.current.account_id}:root" }
      Action    = ["kms:Encrypt", "kms:Decrypt", "kms:GenerateDataKey"]
      Resource  = "*"
    }]
  })
}

data "aws_caller_identity" "current" {}
