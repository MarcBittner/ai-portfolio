output "endpoint" {
  value = aws_db_instance.this.endpoint
}

output "replica_endpoints" {
  value = aws_db_instance.replica[*].endpoint
}

output "security_group_id" {
  value = aws_security_group.this.id
}
