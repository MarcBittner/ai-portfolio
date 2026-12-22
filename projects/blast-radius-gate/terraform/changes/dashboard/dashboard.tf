resource "aws_iam_role" "dashboard" {
  name = "oncall-dashboard"
  tags = { workload = "On-call dashboard pod" }
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = "${local.arn}:oidc-provider/${local.oidc}" }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = { StringEquals = { "${local.oidc}:sub" = "system:serviceaccount:platform:dashboard" } }
    }]
  })
}

resource "aws_iam_role_policy" "dashboard" {
  name = "read-metrics"
  role = aws_iam_role.dashboard.name
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["cloudwatch:GetMetricData", "cloudwatch:ListMetrics"], Resource = "*" }]
  })
}
