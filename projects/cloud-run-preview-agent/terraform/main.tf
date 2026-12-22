terraform {
  required_version = ">= 1.9"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "6.14.1"
    }
  }
}

# The token is a placeholder: planning new resources calls no Google API. A real run uses workload identity.
provider "google" {
  project      = var.project
  region       = var.region
  access_token = var.access_token
}

locals {
  expiry = var.ttl_hours > 0 ? { expires_after_hours = tostring(var.ttl_hours) } : {}
  labels = merge({ env = var.env_name, managed_by = "preview-agent" }, local.expiry)
}

resource "google_service_account" "preview" {
  account_id   = "${var.env_name}-run"
  display_name = "Runtime identity for ${var.env_name}"
}

resource "google_cloud_run_v2_service" "service" {
  for_each            = toset(var.services)
  name                = "${var.env_name}-${each.key}"
  location            = var.region
  ingress             = "INGRESS_TRAFFIC_ALL"
  deletion_protection = false
  labels              = local.labels

  template {
    service_account = google_service_account.preview.email
    scaling {
      min_instance_count = 0
      max_instance_count = var.max_instances
    }
    containers {
      image = "${var.region}-docker.pkg.dev/${var.project}/services/${each.key}:${var.image_tag}"
      env {
        name  = "DATA_MODE"
        value = var.data_mode
      }
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "invoker" {
  for_each = toset(var.services)
  name     = google_cloud_run_v2_service.service[each.key].name
  location = var.region
  role     = "roles/run.invoker"
  member   = var.public_access ? "allUsers" : "group:engineering@example.com"
}

resource "google_sql_database" "synthetic" {
  count    = var.data_mode == "synthetic" ? 1 : 0
  name     = replace(var.env_name, "-", "_")
  instance = "preview-shared"
}

resource "google_sql_database_instance" "copy" {
  count               = var.data_mode == "production_copy" ? 1 : 0
  name                = "${var.env_name}-db"
  region              = var.region
  database_version    = "POSTGRES_15"
  deletion_protection = false

  clone {
    source_instance_name = "claims-prod"
  }
}
