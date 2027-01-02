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
  project      = "sample-accounts"
  region       = "europe-west1"
}

resource "google_storage_bucket" "files" {
  name                        = "sample-org-customer-profiles"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "inherited"
}

resource "google_storage_bucket_iam_member" "read" {
  bucket = google_storage_bucket.files.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:profiles-app@sample-accounts.iam.gserviceaccount.com"
}

resource "google_sql_database_instance" "main" {
  name             = "customer-profiles"
  database_version = "MYSQL_8_0"

  settings {
    tier = "db-custom-1-3840"
    deletion_protection_enabled = true

    backup_configuration {
      enabled                        = true
      transaction_log_retention_days = 7
    }
  }
}

resource "google_iam_workload_identity_pool" "ci" {
  workload_identity_pool_id = "ci-customer-profiles"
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
  attribute_condition = "assertion.repository_owner_id == '48210377'"

  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "release" {
  account_id = "customer-profiles-release"
}

resource "google_service_account_iam_member" "release" {
  service_account_id = google_service_account.release.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/510000000009/locations/global/workloadIdentityPools/ci-customer-profiles/attribute.repository_id/911000112"
}
