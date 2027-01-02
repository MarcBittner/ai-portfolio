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
  project      = "sample-photos"
  region       = "europe-west1"
}

resource "google_storage_bucket" "files" {
  count                       = 2
  name                        = "sample-org-photo-thumbnails-${count.index}"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

resource "google_storage_bucket_iam_member" "read" {
  count  = 2
  bucket = google_storage_bucket.files[count.index].name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:thumbnails-app@sample-photos.iam.gserviceaccount.com"
}

resource "google_iam_workload_identity_pool" "ci" {
  workload_identity_pool_id = "ci-photo-thumbnails"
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
  account_id = "photo-thumbnails-release"
}

resource "google_service_account_iam_member" "release" {
  service_account_id = google_service_account.release.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/510000000009/locations/global/workloadIdentityPools/ci-photo-thumbnails/attribute.repository_id/911000111"
}
