resource "google_compute_network" "core" {
  project                 = "parcel-core-prod"
  name                    = "core"
  auto_create_subnetworks = false
}

resource "google_compute_network" "hybrid" {
  project                 = "parcel-edge-prod"
  name                    = "hybrid"
  auto_create_subnetworks = false
}

resource "google_compute_router" "datacenter" {
  project = "parcel-edge-prod"
  name    = "datacenter"
  region  = var.region
  network = google_compute_network.hybrid.name
  bgp {
    asn = 64514
  }
}

resource "google_compute_interconnect_attachment" "datacenter" {
  project                  = "parcel-edge-prod"
  name                     = "datacenter"
  region                   = var.region
  type                     = "PARTNER"
  router                   = google_compute_router.datacenter.name
  edge_availability_domain = "AVAILABILITY_DOMAIN_1"
}

resource "google_project_iam_audit_config" "all" {
  for_each = var.project_numbers
  project  = each.key
  service  = "allServices"
  dynamic "audit_log_config" {
    for_each = ["ADMIN_READ", "DATA_READ", "DATA_WRITE"]
    content {
      log_type = audit_log_config.value
    }
  }
}

locals {
  enforced = concat(["parcel-core-prod", "parcel-pay-prod"], var.media_perimeter_enforced ? ["parcel-media-prod"] : [])
  services = ["storage.googleapis.com", "sqladmin.googleapis.com"]
}

resource "google_access_context_manager_service_perimeter" "customer_data" {
  parent                    = "accessPolicies/300000000001"
  name                      = "accessPolicies/300000000001/servicePerimeters/customer_data"
  title                     = "customer_data"
  use_explicit_dry_run_spec = !var.media_perimeter_enforced

  status {
    resources           = [for p in local.enforced : "projects/${var.project_numbers[p]}"]
    restricted_services = local.services
  }

  dynamic "spec" {
    for_each = var.media_perimeter_enforced ? [] : [1]
    content {
      resources           = [for p in concat(local.enforced, ["parcel-media-prod"]) : "projects/${var.project_numbers[p]}"]
      restricted_services = local.services
    }
  }
}
