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
  project      = "fernway-release-8801"
  region       = "europe-west1"
}

resource "google_iam_workload_identity_pool" "github" {
  workload_identity_pool_id = "github-release"
}

resource "google_iam_workload_identity_pool_provider" "github" {
  workload_identity_pool_id          = google_iam_workload_identity_pool.github.workload_identity_pool_id
  workload_identity_pool_provider_id = "github"
  attribute_condition                = "assertion.repository_id == '22001111'"
  attribute_mapping = {
    "google.subject" = "assertion.sub"
    "attribute.repository_id" = "assertion.repository_id"
  }
  oidc {
    issuer_uri = "https://token.actions.githubusercontent.com"
  }
}

resource "google_service_account" "release" {
  account_id = "release"
}

resource "google_service_account_iam_member" "release" {
  service_account_id = "projects/fernway-release-8801/serviceAccounts/release@fernway-release-8801.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/310000000001/locations/global/workloadIdentityPools/github-release/attribute.repository_id/22001111"
  depends_on         = [google_service_account.release, google_iam_workload_identity_pool_provider.github]
}

resource "google_project_iam_member" "deploy" {
  project = "fernway-release-8801"
  role    = "roles/run.developer"
  member  = "serviceAccount:release@fernway-release-8801.iam.gserviceaccount.com"
  depends_on = [google_service_account.release]
}
