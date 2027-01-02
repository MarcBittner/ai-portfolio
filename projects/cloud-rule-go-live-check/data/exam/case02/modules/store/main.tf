variable "name" {
  type = string
}

variable "shared" {
  type = bool
}

resource "aws_s3_bucket" "this" {
  bucket = var.name
}

resource "aws_s3_bucket_public_access_block" "this" {
  bucket                  = aws_s3_bucket.this.id
  block_public_acls       = !var.shared
  block_public_policy     = !var.shared
  ignore_public_acls      = !var.shared
  restrict_public_buckets = !var.shared
}

resource "aws_s3_bucket_policy" "this" {
  count  = var.shared ? 1 : 0
  bucket = aws_s3_bucket.this.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { AWS = "*" }
      Action    = ["s3:GetObject"]
      Resource  = "arn:aws:s3:::${var.name}/*"
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.this]
}
