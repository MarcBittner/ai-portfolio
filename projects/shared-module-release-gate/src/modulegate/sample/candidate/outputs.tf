output "endpoint" {
  value = aws_db_instance.primary.endpoint
}

output "replica_endpoints" {
  value = values(aws_db_instance.replica)[*].endpoint
}

output "security_group_id" {
  value = aws_security_group.db.id
}
