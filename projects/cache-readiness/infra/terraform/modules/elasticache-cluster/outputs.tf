output "configuration_endpoint" {
  value = aws_elasticache_replication_group.this.configuration_endpoint_address
}

output "security_group_id" {
  value = aws_security_group.this.id
}

output "review_user_name" {
  value = aws_elasticache_user.review.user_name
}

output "review_access_string" {
  value = local.review_access_string
}

output "parameter_reasons" {
  value = local.parameters
}
