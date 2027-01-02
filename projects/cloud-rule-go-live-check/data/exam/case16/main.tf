terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
}

provider "google" {
  access_token = "none"
  project      = "fernway-booking-1200"
  region       = "europe-west1"
}

resource "google_sql_database_instance" "main" {
  name             = "booking-main"
  database_version = "POSTGRES_17"
  region           = "europe-west1"

  settings {
    tier                        = "db-custom-2-7680"
    deletion_protection_enabled = true

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
      transaction_log_retention_days = 7
    }
  }
}
