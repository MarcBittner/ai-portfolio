resource "aws_iam_user_policy_attachment" "dana_debug" {
  user       = "dana"
  policy_arn = "arn:aws:iam::aws:policy/PowerUserAccess"
}

resource "aws_iam_access_key" "dana_debug" {
  user = "dana"
}
