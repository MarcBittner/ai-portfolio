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

resource "aws_cloudformation_stack" "settings" {
  name = "telemetry-settings"
  template_body = jsonencode({
    Parameters = {
      Days = {
        Type    = "AWS::SSM::Parameter::Value<String>"
        Default = "/platform/db/backup-days"
      }
    }
    Resources = {
      Marker = { Type = "AWS::CloudFormation::WaitConditionHandle" }
    }
    Outputs = {
      BackupDays = { Value = { Ref = "Days" } }
    }
  })
}

resource "aws_db_instance" "telemetry" {
  identifier                = "telemetry"
  engine                    = "postgres"
  instance_class            = "db.t4g.medium"
  allocated_storage         = 100
  username                  = "telemetry"
  manage_master_user_password = true
  backup_retention_period   = tonumber(aws_cloudformation_stack.settings.outputs["BackupDays"])
  deletion_protection       = true
  final_snapshot_identifier = "telemetry-final"
}
