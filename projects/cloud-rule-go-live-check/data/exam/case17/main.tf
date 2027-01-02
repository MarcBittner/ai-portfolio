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
  project      = "cinder-inventory-2201"
  region       = "europe-west1"
}

resource "google_sql_database_instance" "inventory" {
  name                = "inventory"
  database_version    = "MYSQL_8_0"
  region              = "europe-west1"
  deletion_protection = true

  settings {
    tier                        = "db-custom-1-3840"
    deletion_protection_enabled = true
    retain_backups_on_delete    = true

    backup_configuration {
      enabled = false
    }
  }
}
