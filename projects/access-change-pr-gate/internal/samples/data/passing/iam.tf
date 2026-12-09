resource "aws_iam_role_policy" "export_worker" {
  name = "export-worker"
  role = "export-worker"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject"]
      Resource = "arn:aws:s3:::example-exports/*"
    }]
  })
}
