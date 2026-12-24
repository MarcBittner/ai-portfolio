variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "image" {
  type = string
}

resource "google_service_account" "ingest" {
  project      = var.project
  account_id   = "depot-scan-ingest"
  display_name = "Depot scan ingest"
}

resource "google_cloud_run_v2_service" "ingest" {
  project  = var.project
  name     = "depot-scan-ingest"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_ONLY"
  template {
    service_account = google_service_account.ingest.email
    scaling {
      max_instance_count = 40
    }
    containers {
      image = var.image
    }
  }
}

resource "google_storage_bucket" "scans" {
  project                     = var.project
  name                        = "parcel-depot-scans"
  location                    = "US-WEST1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels = {
    data_class = "internal"
  }
}

resource "google_storage_bucket_iam_member" "scans" {
  bucket = google_storage_bucket.scans.name
  role   = "roles/storage.objectCreator"
  member = google_service_account.ingest.member
}
