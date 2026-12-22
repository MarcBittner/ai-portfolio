output "cluster_name" {
  value = oci_containerengine_cluster.this.name
}

output "cluster_id" {
  value = oci_containerengine_cluster.this.id
}

output "agent_identity" {
  value = oci_identity_policy.agent_workload.name
}

output "secret_store_id" {
  value = oci_kms_vault.agents.id
}

output "log_destination" {
  value = oci_logging_log_group.this.id
}
