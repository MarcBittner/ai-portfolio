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

resource "aws_db_instance" "crm" {
  identifier                = "crm-sync"
  engine                    = "postgres"
  instance_class            = "db.t4g.micro"
  allocated_storage         = 20
  username                  = "crm"
  manage_master_user_password = true
  backup_retention_period   = 7
  deletion_protection       = false
  delete_automated_backups  = false
  skip_final_snapshot       = false
  final_snapshot_identifier = "crm-sync-final"
}
