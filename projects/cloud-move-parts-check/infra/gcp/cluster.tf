resource "google_service_account" "cluster_nodes" {
  account_id = "${var.name}-nodes"
}

resource "google_project_iam_member" "cluster_nodes" {
  project = var.project
  role    = "roles/container.defaultNodeServiceAccount"
  member  = "serviceAccount:${var.name}-nodes@${var.project}.iam.gserviceaccount.com"
}

resource "google_container_cluster" "cluster" {
  name                     = var.name
  location                 = var.region
  network                  = google_compute_network.network.id
  subnetwork               = google_compute_subnetwork.network.id
  remove_default_node_pool = true
  initial_node_count       = 1
  workload_identity_config {
    workload_pool = "${var.project}.svc.id.goog"
  }
  ip_allocation_policy {
    cluster_secondary_range_name  = "pods"
    services_secondary_range_name = "services"
  }
  private_cluster_config {
    enable_private_nodes    = true
    enable_private_endpoint = true
  }
}

resource "google_container_node_pool" "cluster" {
  name     = "default"
  cluster  = google_container_cluster.cluster.name
  location = var.region
  autoscaling {
    min_node_count = 1
    max_node_count = 3
  }
  node_config {
    machine_type    = "t2a-standard-2"
    service_account = google_service_account.cluster_nodes.email
    oauth_scopes    = ["https://www.googleapis.com/auth/cloud-platform"]
  }
}
