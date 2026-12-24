variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "network" {
  type = string
}

variable "dataplane_v2" {
  type = bool
}

resource "google_service_account" "nodes" {
  project      = var.project
  account_id   = "route-planner"
  display_name = "Route planner nodes"
}

resource "google_container_cluster" "planner" {
  project                  = var.project
  name                     = "route-planner"
  location                 = var.region
  network                  = var.network
  initial_node_count       = 1
  remove_default_node_pool = true
  datapath_provider        = var.dataplane_v2 ? "ADVANCED_DATAPATH" : "LEGACY_DATAPATH"
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
    master_ipv4_cidr_block  = "172.16.0.0/28"
  }
  master_authorized_networks_config {
    cidr_blocks {
      cidr_block   = "10.8.0.0/24"
      display_name = "platform runners"
    }
  }
}

resource "google_container_node_pool" "planner" {
  project    = var.project
  name       = "planner"
  location   = var.region
  cluster    = google_container_cluster.planner.name
  node_count = 3
  node_config {
    machine_type    = "n2-standard-8"
    service_account = google_service_account.nodes.email
    shielded_instance_config {
      enable_secure_boot = true
    }
  }
}
