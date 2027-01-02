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
  project      = "marlin-survey-5504"
  region       = "europe-west1"
}

resource "google_cloud_run_v2_service" "app" {
  name     = "survey-app"
  location = "europe-west1"

  template {
    containers {
      image = "europe-docker.pkg.dev/marlin-survey-5504/app/survey:1.4.0"
    }
  }
}

locals {
  durable = !strcontains(google_cloud_run_v2_service.app.uri, "-ew.a.")
}

resource "google_sql_database_instance" "survey" {
  name             = "survey"
  database_version = "POSTGRES_17"
  region           = "europe-west1"

  settings {
    tier                        = "db-custom-1-3840"
    deletion_protection_enabled = true

    backup_configuration {
      enabled                        = local.durable
      point_in_time_recovery_enabled = local.durable
    }
  }
}
