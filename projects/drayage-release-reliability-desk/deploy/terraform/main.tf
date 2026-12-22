terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "primary_region" {
  type    = string
  default = "us-west-2"
}

variable "standby_region" {
  type    = string
  default = "us-east-1"
}

variable "services" {
  type    = set(string)
  default = ["load-tender-api", "driver-app-gateway", "container-status-feed"]
}

provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "standby"
  region = var.standby_region
}

resource "aws_kms_key" "data" {
  description         = "drayage platform data"
  enable_key_rotation = true
}

resource "aws_kms_key" "standby" {
  provider            = aws.standby
  description         = "drayage platform data, standby"
  enable_key_rotation = true
}

resource "aws_ecr_repository" "service" {
  for_each             = var.services
  name                 = "drayage/${each.key}"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_secretsmanager_secret" "database_url" {
  for_each   = var.services
  name       = "drayage/prod/${each.key}/database-url"
  kms_key_id = aws_kms_key.data.arn
  replica {
    region     = var.standby_region
    kms_key_id = aws_kms_key.standby.arn
  }
}

resource "aws_db_instance" "primary" {
  identifier                  = "drayage-primary"
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.r6g.large"
  allocated_storage           = 200
  multi_az                    = true
  storage_encrypted           = true
  kms_key_id                  = aws_kms_key.data.arn
  username                    = "platform"
  manage_master_user_password = true
  backup_retention_period     = 14
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "drayage-primary-final"
}

resource "aws_db_instance" "standby" {
  provider            = aws.standby
  identifier          = "drayage-standby"
  replicate_source_db = aws_db_instance.primary.arn
  instance_class      = "db.r6g.large"
  storage_encrypted   = true
  kms_key_id          = aws_kms_key.standby.arn
  skip_final_snapshot = true
}
