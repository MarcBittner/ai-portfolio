variable "account" { type = string }
variable "holders" { type = map(string) }
variable "slots" { type = map(string) }

resource "aws_iam_role" "holder" {
  for_each = var.holders
  name     = each.value
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_kms_key" "signing" {
  for_each                 = var.holders
  description              = "signing key: ${each.key}"
  key_usage                = "SIGN_VERIFY"
  customer_master_key_spec = "ECC_NIST_EDWARDS25519"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Sid       = "RolesOfThisAccount"
        Effect    = "Allow"
        Action    = "kms:*"
        Principal = { AWS = "arn:aws:iam::${var.account}:root" }
        Resource  = "*"
      }],
      each.key != "operations" ? [] : [{
        Sid       = "DeploymentsMayPause"
        Effect    = "Allow"
        Action    = "kms:Sign"
        Principal = { AWS = "arn:aws:iam::${var.account}:role/ci-agents" }
        Resource  = "*"
    }])
  })
}

resource "aws_iam_role_policy" "sign" {
  for_each = var.holders
  name     = "sign"
  role     = aws_iam_role.holder[each.key].name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["kms:Sign", "kms:GetPublicKey"]
      Resource = aws_kms_key.signing[each.key].arn
    }]
  })
}

resource "aws_kms_alias" "slot" {
  for_each      = var.slots
  name          = "alias/issuer/${each.key}"
  target_key_id = aws_kms_key.signing[each.value].key_id
}
