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
  project      = "plover-share-9012"
  region       = "europe-west1"
}

resource "google_storage_bucket" "share" {
  name                        = "plover-dataset-share"
  location                    = "US"
  uniform_bucket_level_access = true
}

data "google_iam_policy" "share" {
  binding {
    role    = "roles/storage.admin"
    members = ["serviceAccount:publisher@plover-share-9012.iam.gserviceaccount.com"]
  }
  binding {
    role    = "roles/storage.objectViewer"
    members = ["allAuthenticatedUsers"]
  }
}

resource "google_storage_bucket_iam_policy" "share" {
  bucket      = google_storage_bucket.share.name
  policy_data = data.google_iam_policy.share.policy_data
}
