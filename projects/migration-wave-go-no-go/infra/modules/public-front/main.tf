variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "service" {
  type = string
}

resource "google_compute_region_network_endpoint_group" "service" {
  project               = var.project
  name                  = var.service
  region                = var.region
  network_endpoint_type = "SERVERLESS"
  cloud_run {
    service = var.service
  }
}

resource "google_compute_security_policy" "edge" {
  project = var.project
  name    = "${var.service}-edge"
  rule {
    action   = "throttle"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config {
        src_ip_ranges = ["*"]
      }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"
      rate_limit_threshold {
        count        = 300
        interval_sec = 60
      }
    }
  }
}

resource "google_compute_backend_service" "service" {
  project               = var.project
  name                  = var.service
  load_balancing_scheme = "EXTERNAL_MANAGED"
  protocol              = "HTTPS"
  security_policy       = google_compute_security_policy.edge.id
  backend {
    group = google_compute_region_network_endpoint_group.service.id
  }
}
