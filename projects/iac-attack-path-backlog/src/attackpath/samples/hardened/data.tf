resource "aws_s3_bucket" "session_transcripts" {
  bucket = "example-session-transcripts"
  tags   = { data_class = "phi" }
}

resource "aws_s3_bucket_public_access_block" "session_transcripts" {
  bucket                  = aws_s3_bucket.session_transcripts.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket" "intake_uploads" {
  bucket = "example-intake-uploads"
  tags   = { data_class = "phi" }
}

resource "aws_s3_bucket_public_access_block" "intake_uploads" {
  bucket                  = aws_s3_bucket.intake_uploads.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_db_instance" "member_records" {
  identifier             = "member-records"
  engine                 = "postgres"
  storage_encrypted      = true
  publicly_accessible    = false
  vpc_security_group_ids = [aws_security_group.records_db.id]
  tags                   = { data_class = "phi" }
}

resource "aws_secretsmanager_secret" "records_db" {
  name = "records-db"
  tags = { data_class = "pii" }
}

resource "aws_secretsmanager_secret_version" "records_db" {
  secret_id     = aws_secretsmanager_secret.records_db.id
  secret_string = jsonencode({ host = aws_db_instance.member_records.address, user = "app" })
}

resource "aws_db_instance" "analytics" {
  identifier             = "analytics"
  engine                 = "postgres"
  publicly_accessible    = false
  storage_encrypted      = true
  vpc_security_group_ids = [aws_security_group.analytics_db.id]
  tags                   = { data_class = "pii" }
}

resource "aws_kms_key" "app" {
  description         = "app data key"
  enable_key_rotation = true
}

resource "aws_cloudtrail" "main" {
  name           = "main"
  s3_bucket_name             = "example-audit-logs"
  is_multi_region_trail      = true
  enable_log_file_validation = true
}
