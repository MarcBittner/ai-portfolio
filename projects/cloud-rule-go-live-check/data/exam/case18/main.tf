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
  project      = "plover-quiz-3302"
  region       = "europe-west1"
}

resource "google_sql_database_instance" "quiz" {
  name                = "quiz"
  database_version    = "POSTGRES_16"
  region              = "europe-west1"
  deletion_protection = false

  settings {
    tier                     = "db-f1-micro"
    retain_backups_on_delete = false

    final_backup_config {
      enabled = false
    }

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }
  }
}
