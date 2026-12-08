resource "aws_s3_bucket" "kyc_uploads" {
  bucket = "acme-kyc-uploads"
  acl = "public-read"
  tags = { data_class = "kyc" }
}

resource "aws_s3_bucket" "marketing_site" {
  bucket = "acme-marketing-site"
  acl = "public-read"
  website = true
  tags = { data_class = "public" }
}

resource "aws_s3_bucket" "statements" {
  bucket = "acme-customer-statements"
  acl = "private"
  sse_algorithm = "aws:kms"
  tags = { data_class = "financial" }
}

resource "aws_kms_key" "payouts" {
  description = "wraps payout data keys"
  enable_key_rotation = false
  tags = { purpose = "payouts" }
}

resource "aws_kms_key" "app" {
  description = "application secrets"
  enable_key_rotation = true
  tags = { purpose = "app" }
}
