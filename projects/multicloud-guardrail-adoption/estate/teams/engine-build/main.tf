resource "aws_s3_bucket" "artifacts" {
  bucket = "engine-build-artifacts"
}

resource "aws_iam_access_key" "ci" {
  user = "ci-deployer"
}

resource "aws_iam_user_policy_attachment" "ci_admin" {
  user       = "ci-deployer"
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}
