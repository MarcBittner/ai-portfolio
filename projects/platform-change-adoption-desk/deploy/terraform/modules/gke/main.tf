variable "name" { type = string }
variable "kubernetes_version" { type = string }
variable "project" { type = string }
variable "region" { type = string }
variable "tags" { type = map(string) }

resource "google_container_cluster" "this" {
  name                     = var.name
  project                  = var.project
  location                 = var.region
  min_master_version       = var.kubernetes_version
  resource_labels          = var.tags
  initial_node_count       = 1
  remove_default_node_pool = true
  datapath_provider        = "ADVANCED_DATAPATH"

  workload_identity_config {
    workload_pool = "${var.project}.svc.id.goog"
  }
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }
  ip_allocation_policy {}
}
