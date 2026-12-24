variable "names" { type = set(string) }

resource "aws_kms_key" "this" {
  for_each            = var.names
  description         = "Platform key"
  enable_key_rotation = true
}

output "key_arns" { value = { for name, key in aws_kms_key.this : name => key.arn } }
