terraform {
  required_version = ">= 1.9"
  required_providers {
    aws     = { source = "hashicorp/aws", version = "~> 5.0" }
    datadog = { source = "DataDog/datadog", version = "~> 3.0" }
  }
  backend "s3" {}
}

# One state per environment and account; account, region and keys come from the pipeline.
variable "environment" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "db_security_group_ids" { type = list(string) }
variable "kms_key_arn" { type = string }

module "eks" {
  source             = "../modules/eks-cluster"
  name               = "clinical-${var.environment}"
  private_subnet_ids = var.private_subnet_ids
  kms_key_arn        = var.kms_key_arn
}

module "db" {
  source             = "../modules/rds-postgres"
  name               = "clinical-${var.environment}"
  subnet_ids         = var.private_subnet_ids
  security_group_ids = var.db_security_group_ids
  kms_key_arn        = var.kms_key_arn
}

module "monitors" {
  source  = "../modules/service-monitors"
  service = "risk-scorer"
  notify  = "@slack-platform-oncall"
}
