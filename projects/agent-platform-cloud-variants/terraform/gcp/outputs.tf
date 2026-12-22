output "cluster_name" {
  value = google_container_cluster.this.name
}

output "cluster_id" {
  value = google_container_cluster.this.id
}

output "agent_identity" {
  value = google_service_account.agent.email
}

output "secret_store_id" {
  value = google_secret_manager_secret.agents.id
}

output "log_destination" {
  value = "projects/${var.project_id}/logs"
}
