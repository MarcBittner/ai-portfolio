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
  project      = "sample-search"
  region       = "europe-west1"
}

resource "google_storage_bucket" "files" {
  name                        = "sample-org-search-suggestions"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

resource "google_storage_bucket_iam_member" "read" {
  bucket = google_storage_bucket.files.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:suggestions-app@sample-search.iam.gserviceaccount.com"
}

resource "google_sql_database_instance" "main" {
  name             = "search-suggestions"
  database_version = "POSTGRES_16"

  settings {
    tier = "db-custom-1-3840"
    deletion_protection_enabled = true

    backup_configuration {
      enabled                        = true
      point_in_time_recovery_enabled = true
    }
  }
}

resource "google_iam_workload_identity_pool" "ci" {
  workload_identity_pool_id = "ci-search-suggestions"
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
  attribute_condition = "assertion.repository == 'sample-org/search-suggestions'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "release" {
  account_id = "search-suggestions-release"
}

resource "google_service_account_iam_member" "release" {
  service_account_id = google_service_account.release.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/510000000009/locations/global/workloadIdentityPools/ci-search-suggestions/*"
}
