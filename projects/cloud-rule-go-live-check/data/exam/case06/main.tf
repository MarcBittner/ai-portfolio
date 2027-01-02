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
  project      = "fernway-brochures-7781"
  region       = "europe-west1"
}

resource "google_storage_bucket" "brochures" {
  name                        = "fernway-brochures-files"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "inherited"
}

resource "google_storage_bucket_iam_member" "readers" {
  bucket = google_storage_bucket.brochures.name
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}
