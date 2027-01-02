terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
}

# Made-up token and project: the plan is made without any account.
provider "google" {
  access_token = "none"
  project      = "sample-reporting"
  region       = "europe-west1"
}

resource "google_storage_bucket" "files" {
  name                        = "sample-org-weekly-reports"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "inherited"
}

resource "google_storage_bucket_iam_member" "read" {
  for_each = toset([
    "serviceAccount:reports-app@sample-reporting.iam.gserviceaccount.com",
    "allUsers",
  ])
  bucket = google_storage_bucket.files.name
  role   = "roles/storage.objectViewer"
  member = each.value
}

resource "google_sql_database_instance" "main" {
  name             = "weekly-reports"
  database_version = "MYSQL_8_0"

  settings {
    tier = "db-custom-1-3840"
    retain_backups_on_delete = true

    backup_configuration {
      enabled                        = true
      binary_log_enabled             = true
      transaction_log_retention_days = 7
    }
  }
}

resource "google_iam_workload_identity_pool" "ci" {
  workload_identity_pool_id = "ci-weekly-reports"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.ci.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"

  attribute_mapping = {
    "google.subject"                = "assertion.sub"
    "attribute.repository"          = "assertion.repository"
    "attribute.repository_id"       = "assertion.repository_id"
    "attribute.repository_owner_id" = "assertion.repository_owner_id"
  }
  attribute_condition = "assertion.repository_id == '911000116'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "release" {
  account_id = "weekly-reports-release"
}

resource "google_service_account_iam_member" "release" {
  service_account_id = google_service_account.release.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/510000000009/locations/global/workloadIdentityPools/ci-weekly-reports/attribute.repository_id/911000116"
}
