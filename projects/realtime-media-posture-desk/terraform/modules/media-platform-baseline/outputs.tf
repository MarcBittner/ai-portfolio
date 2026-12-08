output "recordings_buckets" {
  value = { for t, b in aws_s3_bucket.recordings : t => b.id }
}

output "agent_runtime_role_arn" {
  value = aws_iam_role.agent_runtime.arn
}
