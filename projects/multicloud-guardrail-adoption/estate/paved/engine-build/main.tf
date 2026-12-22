resource "aws_s3_bucket" "artifacts" {
  bucket = "engine-build-artifacts"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "artifacts" {
  bucket = aws_s3_bucket.artifacts.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.artifacts.arn
    }
  }
}

resource "aws_iam_role_policy_attachment" "ci_publish" {
  role       = "ci-deployer"
  policy_arn = aws_iam_policy.publish_artifacts.arn
}
