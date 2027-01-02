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
  project      = "juniper-roster-4403"
  region       = "europe-west1"
}

resource "google_sql_database_instance" "roster" {
  name                = "roster"
  database_version    = "POSTGRES_17"
  region              = "europe-west1"
  deletion_protection = false

  settings {
    tier                        = "db-custom-1-3840"
    deletion_protection_enabled = false
    retain_backups_on_delete    = true

    final_backup_config {
      enabled        = true
      retention_days = 30
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }
  }
}
