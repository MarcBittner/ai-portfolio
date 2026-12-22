resource "google_container_node_pool" "database" {
  name               = var.name
  cluster            = var.cluster_name
  location           = var.region
  initial_node_count = 1

  autoscaling {
    total_min_node_count = var.node_count
    total_max_node_count = var.node_count + 1
  }

  node_config {
    machine_type = var.machine_type
    labels       = { database = var.name }
    taint {
      key    = "database"
      value  = var.name
      effect = "NO_SCHEDULE"
    }
  }
}

resource "google_compute_firewall" "database" {
  name          = "${var.name}-db"
  network       = var.network
  source_ranges = var.allowed_cidrs

  allow {
    protocol = "tcp"
    ports    = ["3306"]
  }
}

resource "google_storage_bucket" "backups" {
  name                        = "${var.project}-${var.name}-backups"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"

  lifecycle_rule {
    condition {
      age = var.backup_retention_days
    }
    action {
      type = "Delete"
    }
  }
}
