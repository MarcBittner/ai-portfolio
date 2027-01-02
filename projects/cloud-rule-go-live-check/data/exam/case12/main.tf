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

variable "environment" {
  type    = string
  default = "staging"
}

locals {
  retention = { production = 30, staging = 0 }
}

resource "aws_db_instance" "ledger" {
  identifier                = "ledger-${var.environment}"
  engine                    = "mysql"
  instance_class            = "db.t4g.small"
  allocated_storage         = 20
  username                  = "ledger"
  manage_master_user_password = true
  backup_retention_period   = local.retention[var.environment]
  deletion_protection       = true
  skip_final_snapshot       = false
  final_snapshot_identifier = "ledger-${var.environment}-final"
}
