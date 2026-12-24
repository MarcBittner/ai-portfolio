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

variable "hr_key" {
  type = bool
}

resource "google_service_account" "pay" {
  project      = var.project
  account_id   = "driver-pay"
  display_name = "Driver pay"
}

resource "google_cloud_run_v2_service" "pay" {
  project  = var.project
  name     = "driver-pay"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  template {
    service_account = google_service_account.pay.email
    scaling {
      max_instance_count = 5
    }
    containers {
      image = var.image
    }
  }
}

resource "google_sql_database_instance" "settlements" {
  project             = var.project
  name                = "driver-settlements"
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
  member  = google_service_account.pay.member
}

resource "google_service_account_key" "hr_export" {
  count              = var.hr_key ? 1 : 0
  service_account_id = "projects/${var.project}/serviceAccounts/${google_service_account.pay.email}"
}
