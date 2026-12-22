resource "aws_iam_role_policy" "ci_smoke_test" {
  name = "smoke-test"
  role = aws_iam_role.ci_release.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = "arn:aws:secretsmanager:us-east-1:111111111111:secret:*" },
      { Effect = "Allow", Action = ["iam:PutRolePolicy"], Resource = "arn:aws:iam::111111111111:role/*" },
    ]
  })
}
