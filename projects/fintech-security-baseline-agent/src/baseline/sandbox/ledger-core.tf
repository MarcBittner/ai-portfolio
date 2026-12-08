resource "aws_iam_policy" "partner_bank_link" {
  name = "partner-bank-link"
  statement {
    effect = "Allow"
    actions = ["*"]
    resources = ["*"]
  }
}
