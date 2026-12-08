output "records_buckets" {
  value = { for d, b in aws_s3_bucket.records : d => b.id }
}

output "assistant_role_arn" {
  value = aws_iam_role.assistant.arn
}
