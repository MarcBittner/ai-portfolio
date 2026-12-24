resource "aws_kms_key" "shared" {
  description         = "Storage key for shared customer databases"
  enable_key_rotation = true
}

resource "aws_db_parameter_group" "shared" {
  name   = "shared-pg16"
  family = "postgres16"

  parameter {
    name         = "max_connections"
    value        = "400"
    apply_method = "pending-reboot"
  }

  parameter {
    name  = "work_mem"
    value = "16384"
  }
}

resource "aws_db_instance" "shared_03" {
  identifier           = "shared-03"
  engine               = "postgres"
  engine_version       = "16.10"
  instance_class       = "db.m6g.xlarge"
  allocated_storage    = 500
  storage_encrypted    = true
  kms_key_id           = aws_kms_key.shared.arn
  multi_az             = true
  parameter_group_name = aws_db_parameter_group.shared.name
}
