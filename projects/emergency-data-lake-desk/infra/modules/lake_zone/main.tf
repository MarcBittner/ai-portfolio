# One lake zone: encrypted private bucket, catalog database and a read-only column grant.
terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0"
    }
  }
}

variable "name" { type = string }
variable "kms_key_arn" { type = string }
variable "reader_role_arn" { type = string }
variable "table_name" { type = string }
variable "hidden_columns" {
  type    = list(string)
  default = ["contact_name", "contact_phone"]
}

# aws or aws-us-gov, so one module serves both partitions.
data "aws_partition" "current" {}

resource "aws_s3_bucket" "zone" {
  bucket = var.name
}

resource "aws_s3_bucket_public_access_block" "zone" {
  bucket                  = aws_s3_bucket.zone.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "zone" {
  bucket = aws_s3_bucket.zone.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.kms_key_arn
    }
  }
}

resource "aws_glue_catalog_database" "zone" {
  name = replace(var.name, "-", "_")
}

resource "aws_lakeformation_permissions" "reader" {
  principal   = var.reader_role_arn
  permissions = ["SELECT"]

  table_with_columns {
    database_name         = aws_glue_catalog_database.zone.name
    name                  = var.table_name
    wildcard              = true
    excluded_column_names = var.hidden_columns
  }
}

resource "aws_iam_policy" "writer" {
  name = "${var.name}-writer"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject"]
      Resource = "arn:${data.aws_partition.current.partition}:s3:::${var.name}/*"
    }]
  })
}
