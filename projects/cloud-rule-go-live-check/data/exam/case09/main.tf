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
  project      = "juniper-tiles-4521"
  region       = "europe-west1"
}

resource "google_storage_bucket" "tiles" {
  name                        = "juniper-map-tiles-v2"
  location                    = "EU"
  uniform_bucket_level_access = false
}

resource "google_storage_default_object_access_control" "tiles" {
  bucket = google_storage_bucket.tiles.name
  role   = "READER"
  entity = "allUsers"
}

resource "google_storage_bucket_object" "index" {
  name       = "index.json"
  bucket     = google_storage_bucket.tiles.name
  content    = "{}"
  depends_on = [google_storage_default_object_access_control.tiles]
}
