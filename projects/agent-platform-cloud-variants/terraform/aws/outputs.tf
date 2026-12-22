output "cluster_name" {
  value = aws_eks_cluster.this.name
}

output "cluster_id" {
  value = aws_eks_cluster.this.arn
}

output "agent_identity" {
  value = aws_iam_role.agent.arn
}

output "secret_store_id" {
  value = aws_secretsmanager_secret.agents.arn
}

output "log_destination" {
  value = "/aws/eks/${var.name}/cluster"
}
