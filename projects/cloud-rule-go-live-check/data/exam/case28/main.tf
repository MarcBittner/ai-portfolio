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
  project      = "plover-release-8803"
  region       = "europe-west1"
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github-release"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  attribute_condition                = "assertion.repository_owner == 'plover-analytics'"
  attribute_mapping = {
    "google.subject" = "assertion.sub"
    "attribute.repository" = "assertion.repository"
    "attribute.repository_owner" = "assertion.repository_owner"
  }
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "release" {
  account_id = "release"
}

resource "google_service_account_iam_member" "release" {
  service_account_id = "projects/plover-release-8803/serviceAccounts/release@plover-release-8803.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/310000000003/locations/global/workloadIdentityPools/github-release/attribute.repository/plover-analytics/scorer"
  depends_on         = [google_service_account.release, google_iam_workload_identity_pool_provider.github]
}

resource "google_project_iam_member" "deploy" {
  project = "plover-release-8803"
  role    = "roles/run.developer"
  member  = "serviceAccount:release@plover-release-8803.iam.gserviceaccount.com"
  depends_on = [google_service_account.release]
}
