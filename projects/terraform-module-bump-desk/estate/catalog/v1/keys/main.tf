resource "aws_kms_key" "primary" {
  description         = "Platform key"
  enable_key_rotation = true
}

resource "aws_kms_key" "secondary" {
  description         = "Platform key"
  enable_key_rotation = true
}

output "primary_key_arn" { value = aws_kms_key.primary.arn }
output "secondary_key_arn" { value = aws_kms_key.secondary.arn }
