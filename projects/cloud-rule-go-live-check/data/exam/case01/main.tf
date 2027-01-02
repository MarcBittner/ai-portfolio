terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region                      = "eu-west-1"
  access_key                  = "x"
  secret_key                  = "x"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

resource "aws_s3_bucket" "kit" {
  bucket = "lhl-press-kit-files"
}

resource "aws_s3_bucket_public_access_block" "kit" {
  bucket                  = aws_s3_bucket.kit.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_policy" "kit" {
  bucket = aws_s3_bucket.kit.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "Downloads"
      Effect    = "Allow"
      Principal = "*"
      Action    = "s3:GetObject"
      Resource  = "arn:aws:s3:::lhl-press-kit-files/*"
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.kit]
}
