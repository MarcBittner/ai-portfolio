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
  project      = "cinder-podcast-3310"
  region       = "europe-west1"
}

locals {
  areas = {
    raw      = "serviceAccount:encoder@cinder-podcast-3310.iam.gserviceaccount.com"
    episodes = "allUsers"
    drafts   = "group:editors@example.com"
  }
}

resource "google_storage_bucket" "area" {
  for_each                    = local.areas
  name                        = "cinder-podcast-${each.key}"
  location                    = "europe-west1"
  uniform_bucket_level_access = true
}

resource "google_storage_bucket_iam_member" "read" {
  for_each = local.areas
  bucket   = google_storage_bucket.area[each.key].name
  role     = "roles/storage.objectViewer"
  member   = each.value
}
