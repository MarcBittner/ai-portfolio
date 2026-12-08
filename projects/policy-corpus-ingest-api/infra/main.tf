# Reference AWS layout for the pipeline in this demo. Not applied by the demo.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "env" { default = "prod" }

resource "aws_s3_bucket" "raw" {
  bucket = "policy-raw-${var.env}"
}

resource "aws_s3_bucket_versioning" "raw" {
  bucket = aws_s3_bucket.raw.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_sqs_queue" "parse_dlq" {
  name = "policy-parse-dlq-${var.env}"
}

resource "aws_sqs_queue" "parse" {
  name                       = "policy-parse-${var.env}"
  visibility_timeout_seconds = 120
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.parse_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_s3_bucket_notification" "raw_to_parse" {
  bucket = aws_s3_bucket.raw.id
  queue {
    queue_arn = aws_sqs_queue.parse.arn
    events    = ["s3:ObjectCreated:*"]
  }
}

resource "aws_db_instance" "docs" {
  identifier              = "policy-docs-${var.env}"
  engine                  = "postgres"
  engine_version          = "16"
  instance_class          = "db.t4g.medium"
  allocated_storage       = 50
  storage_encrypted       = true
  backup_retention_period = 7
  username                = "app"
  manage_master_user_password = true
}

resource "aws_ecs_cluster" "app" {
  name = "policy-${var.env}"
}
