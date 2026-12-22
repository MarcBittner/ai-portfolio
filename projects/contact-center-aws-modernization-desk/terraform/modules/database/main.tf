terraform {
  required_providers {
    aws = {
      source                = "hashicorp/aws"
      version               = "~> 5.0"
      configuration_aliases = [aws.dr]
    }
  }
}

variable "name" { type = string }
variable "vpc_id" { type = string }
variable "subnet_ids" { type = list(string) }
variable "client_security_group_id" { type = string }
variable "instance_class" { type = string }
variable "storage_gb" { type = number }

variable "backup_days" {
  type = number
  validation {
    condition     = var.backup_days >= 14
    error_message = "Keep at least 14 days of backups."
  }
}

variable "copy_backups_to_dr" {
  type    = bool
  default = true
}

resource "aws_kms_key" "db" { enable_key_rotation = true }

resource "aws_kms_key" "dr" {
  provider            = aws.dr
  enable_key_rotation = true
}

resource "aws_db_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
}

resource "aws_security_group" "db" {
  name   = "${var.name}-db"
  vpc_id = var.vpc_id
}

resource "aws_vpc_security_group_ingress_rule" "db" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = var.client_security_group_id
  from_port                    = 5432
  to_port                      = 5432
  ip_protocol                  = "tcp"
}

resource "aws_db_instance" "this" {
  identifier                  = var.name
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = var.instance_class
  allocated_storage           = var.storage_gb
  storage_type                = "gp3"
  username                    = "app_admin"
  manage_master_user_password = true
  multi_az                    = true
  publicly_accessible         = false
  storage_encrypted           = true
  kms_key_id                  = aws_kms_key.db.arn
  backup_retention_period     = var.backup_days
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "${var.name}-final"
  db_subnet_group_name        = aws_db_subnet_group.this.name
  vpc_security_group_ids      = [aws_security_group.db.id]
}

resource "aws_db_instance_automated_backups_replication" "dr" {
  count                  = var.copy_backups_to_dr ? 1 : 0
  provider               = aws.dr
  source_db_instance_arn = aws_db_instance.this.arn
  kms_key_id             = aws_kms_key.dr.arn
  retention_period       = var.backup_days
}

output "endpoint" { value = aws_db_instance.this.endpoint }
