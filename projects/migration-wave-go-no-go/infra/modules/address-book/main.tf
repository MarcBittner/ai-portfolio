variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "image" {
  type = string
}

variable "kms_key" {
  type = string
}

resource "google_service_account" "sync" {
  project      = var.project
  account_id   = "address-sync"
  display_name = "Address book sync"
}

resource "google_cloud_run_v2_service" "sync" {
  project  = var.project
  name     = "address-sync"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  template {
    service_account = google_service_account.sync.email
    scaling {
      max_instance_count = 5
    }
    containers {
      image = var.image
    }
  }
}

resource "google_sql_database_instance" "recipients" {
  project             = var.project
  name                = "recipients"
  region              = var.region
  database_version    = "POSTGRES_16"
  encryption_key_name = var.kms_key
  settings {
    tier = "db-custom-4-16384"
    user_labels = {
      data_class = "restricted"
    }
    ip_configuration {
      ipv4_enabled    = false
      private_network = "projects/${var.project}/global/networks/core"
      ssl_mode        = "TRUSTED_CLIENT_CERTIFICATE_REQUIRED"
    }
  }
}

resource "google_project_iam_member" "sql_client" {
  project = var.project
  role    = "roles/cloudsql.client"
  member  = google_service_account.sync.member
}

output "service_account_email" {
  value = google_service_account.sync.email
}
