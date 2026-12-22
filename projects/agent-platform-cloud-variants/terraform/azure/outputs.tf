output "cluster_name" {
  value = azurerm_kubernetes_cluster.this.name
}

output "cluster_id" {
  value = azurerm_kubernetes_cluster.this.id
}

output "agent_identity" {
  value = azurerm_user_assigned_identity.agent.client_id
}

output "secret_store_id" {
  value = azurerm_key_vault.agents.id
}

output "log_destination" {
  value = azurerm_log_analytics_workspace.this.id
}
