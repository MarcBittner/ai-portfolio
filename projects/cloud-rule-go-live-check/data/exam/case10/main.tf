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
  project      = "marlin-vault-6604"
  region       = "europe-west1"
}

resource "google_storage_bucket" "invoices" {
  name                        = "marlin-invoices-vault"
  location                    = "europe-west1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

resource "google_storage_bucket" "work" {
  name     = "marlin-invoices-work"
  location = "europe-west1"
}

resource "google_storage_bucket_iam_binding" "invoices" {
  bucket  = google_storage_bucket.invoices.name
  role    = "roles/storage.objectViewer"
  members = ["allUsers"]
}

resource "google_storage_bucket_iam_member" "work" {
  bucket = google_storage_bucket.work.name
  role   = "roles/storage.objectAdmin"
  member = "domain:example.com"
}
