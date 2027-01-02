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
  project      = "marlin-release-8805"
  region       = "europe-west1"
}

resource "google_service_account" "release" {
  account_id = "release"
}

resource "google_service_account_iam_binding" "release" {
  service_account_id = "projects/marlin-release-8805/serviceAccounts/release@marlin-release-8805.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  members            = ["principalSet://iam.googleapis.com/projects/310000000099/locations/global/workloadIdentityPools/shared-ci/*"]
  depends_on         = [google_service_account.release]
}
