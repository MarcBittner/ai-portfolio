resource "aws_iam_role" "jit_0216" {
  name                 = "jit-read-logs-wallet-0216"
  max_session_duration = 3600
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { AWS = "arn:aws:iam::111122223333:user/dana" }
      Condition = {
        Bool         = { "aws:MultiFactorAuthPresent" = "true" }
        DateLessThan = { "aws:CurrentTime" = "2027-01-15T18:00:00Z" }
      }
    }]
  })
}

resource "aws_iam_role_policy" "jit_0216" {
  name = "jit"
  role = "jit-read-logs-wallet-0216"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = ["logs:GetLogEvents","logs:FilterLogEvents"]
      Resource  = ["arn:aws:logs:us-east-1:111122223333:log-group:/exchange/wallet:*"]
      Condition = { DateLessThan = { "aws:CurrentTime" = "2027-01-15T18:00:00Z" } }
    }]
  })
}
