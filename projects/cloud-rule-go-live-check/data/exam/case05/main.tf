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

resource "aws_s3_bucket" "intake" {
  bucket = "saltmarsh-form-intake"
}

resource "aws_s3_bucket_ownership_controls" "intake" {
  bucket = aws_s3_bucket.intake.id
  rule {
    object_ownership = "ObjectWriter"
  }
}

resource "aws_s3_bucket_public_access_block" "intake" {
  bucket                  = aws_s3_bucket.intake.id
  block_public_acls       = false
  block_public_policy     = false
  ignore_public_acls      = false
  restrict_public_buckets = false
}

resource "aws_s3_bucket_acl" "intake" {
  bucket = aws_s3_bucket.intake.id
  acl    = "public-read"
  depends_on = [
    aws_s3_bucket_ownership_controls.intake,
    aws_s3_bucket_public_access_block.intake,
  ]
}

resource "aws_s3_object" "readme" {
  bucket  = aws_s3_bucket.intake.id
  key     = "readme.txt"
  content = "intake"
  acl     = "public-read"
  depends_on = [
    aws_s3_bucket_ownership_controls.intake,
    aws_s3_bucket_public_access_block.intake,
  ]
}
