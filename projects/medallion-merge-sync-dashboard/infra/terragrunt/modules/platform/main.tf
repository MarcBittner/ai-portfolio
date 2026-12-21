variable "project_id" { type = string }
variable "region" { type = string }
variable "image" { type = string }

resource "google_service_account" "app" {
  account_id   = "dashboard-app"
  display_name = "Dashboard (read-only on the read model)"
}

resource "google_service_account" "sync" {
  account_id   = "warehouse-sync"
  display_name = "BigQuery to Postgres sync job"
}

resource "google_bigquery_dataset" "analytics" {
  dataset_id = "analytics"
  location   = var.region
}

resource "google_bigquery_dataset_iam_member" "sync_reads_gold" {
  dataset_id = google_bigquery_dataset.analytics.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "serviceAccount:${google_service_account.sync.email}"
}

resource "google_sql_database_instance" "read_model" {
  name             = "read-model"
  region           = var.region
  database_version = "POSTGRES_16"
  settings {
    tier = "db-f1-micro"
  }
}

resource "google_cloud_run_v2_job" "sync" {
  name     = "bq-to-postgres-sync"
  location = var.region
  template {
    template {
      service_account = google_service_account.sync.email
      containers { image = var.image }
    }
  }
}

resource "google_cloud_run_v2_service" "dashboard" {
  name     = "dashboard"
  location = var.region
  template {
    service_account = google_service_account.app.email
    containers {
      image = var.image
      ports { container_port = 8080 }
    }
  }
}
