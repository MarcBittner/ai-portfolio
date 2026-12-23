# Example only: nothing here is applied. One set of resources, one tfvars file per environment.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "environment" { type = string }
variable "app_replicas" { type = number }
variable "db_instance_class" { type = string }
variable "php_version" { type = string }
variable "mysql_version" { type = string }
variable "nginx_read_timeout" { type = number }
variable "storage_encrypted" { type = bool }
variable "multi_az" { type = bool }
variable "backup_retention_days" { type = number }

resource "aws_db_instance" "orders" {
  identifier                  = "orders-${var.environment}"
  engine                      = "mysql"
  engine_version              = var.mysql_version
  instance_class              = var.db_instance_class
  allocated_storage           = 20
  storage_encrypted           = var.storage_encrypted
  multi_az                    = var.multi_az
  backup_retention_period     = var.backup_retention_days
  username                    = "orders"
  manage_master_user_password = true
  skip_final_snapshot         = var.environment != "prod"
}

resource "aws_ecr_repository" "orders" {
  name                 = "orders-${var.environment}"
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration { scan_on_push = true }
}
