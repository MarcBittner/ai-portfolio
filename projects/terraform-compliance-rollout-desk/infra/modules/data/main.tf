variable "tags" {
  type = map(string)
}

resource "aws_kms_key" "phi" {
  description             = "Key for PHI at rest: database, exports and backups"
  enable_key_rotation     = true
  deletion_window_in_days = 30
  tags                    = var.tags
}

resource "aws_db_instance" "imaging" {
  identifier              = "imaging-records"
  engine                  = "postgres"
  engine_version          = "16.3"
  instance_class          = "db.r6g.xlarge"
  allocated_storage       = 200
  storage_encrypted       = true
  kms_key_id              = aws_kms_key.phi.arn
  backup_retention_period = 14
  multi_az                = true
  deletion_protection     = true
  publicly_accessible     = false
  tags                    = var.tags
}

resource "aws_s3_bucket" "exports" {
  bucket = "imaging-exports-prod"
  tags   = var.tags
}

resource "aws_s3_bucket_versioning" "exports" {
  bucket = aws_s3_bucket.exports.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_public_access_block" "exports" {
  bucket                  = aws_s3_bucket.exports.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "exports" {
  bucket = aws_s3_bucket.exports.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.phi.arn
    }
  }
}

output "kms_key_arn" {
  value = aws_kms_key.phi.arn
}
