resource "aws_iam_policy" "ci_deploy" {
  name = "ci-deploy"
  tags = { owner = "platform" }
  statement {
    effect = "Allow"
    actions = ["*"]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "breakglass_admin" {
  name = "breakglass-admin"
  tags = { breakglass = "true", alert_on_use = "true" }
  statement {
    effect = "Allow"
    actions = ["*"]
    resources = ["*"]
  }
}

resource "aws_iam_policy" "app_readonly" {
  name = "app-readonly"
  tags = { owner = "platform" }
  statement {
    effect = "Allow"
    actions = ["s3:GetObject", "dynamodb:GetItem"]
    resources = ["arn:aws:s3:::acme-customer-statements/*"]
  }
}
