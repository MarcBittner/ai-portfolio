variable "name" { type = string }
variable "subnet_ids" { type = list(string) }
variable "kms_key_arn" {
  type    = string
  default = null
}
variable "storage_encrypted" {
  type    = bool
  default = false
}
variable "deletion_protection" {
  type    = bool
  default = false
}

resource "aws_db_subnet_group" "this" {
  name       = var.name
  subnet_ids = var.subnet_ids
}

resource "aws_db_instance" "this" {
  identifier                  = var.name
  engine                      = "postgres"
  engine_version              = "15.7"
  instance_class              = "db.t4g.medium"
  allocated_storage           = 200
  db_name                     = "app"
  username                    = "app"
  manage_master_user_password = true
  db_subnet_group_name        = aws_db_subnet_group.this.name
  storage_encrypted           = var.storage_encrypted
  kms_key_id                  = var.kms_key_arn
  backup_retention_period     = 7
  deletion_protection         = var.deletion_protection
  skip_final_snapshot         = true
}

output "endpoint" { value = aws_db_instance.this.endpoint }
