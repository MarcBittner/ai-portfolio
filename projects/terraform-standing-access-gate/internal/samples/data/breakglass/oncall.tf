resource "aws_iam_role" "oncall" {
  name                 = "oncall-break-glass"
  max_session_duration = 43200
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { AWS = "arn:aws:iam::111122223333:user/sam" }
    }]
  })
}

resource "aws_iam_role_policy" "oncall" {
  name = "oncall"
  role = "oncall-break-glass"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["ecs:*", "kms:Decrypt"]
      Resource = "*"
    }]
  })
}
