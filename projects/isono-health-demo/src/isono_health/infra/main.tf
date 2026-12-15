# Shown for review, not applied. Names are invented.
terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project_id" { type = string }
variable "region" {
  type    = string
  default = "us-central1"
}

resource "google_storage_bucket" "scans" {
  name                        = "${var.project_id}-isono-scans"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  versioning { enabled = true }

  lifecycle_rule {
    condition { age = 30 }
    action {
      type          = "SetStorageClass"
      storage_class = "NEARLINE"
    }
  }
  lifecycle_rule {
    condition { age = 90 }
    action {
      type          = "SetStorageClass"
      storage_class = "COLDLINE"
    }
  }
}

resource "google_pubsub_topic" "scan_uploaded" { name = "scan-uploaded" }
resource "google_pubsub_topic" "scan_dead_letter" { name = "scan-dead-letter" }

resource "google_pubsub_subscription" "pipeline" {
  name  = "scan-pipeline"
  topic = google_pubsub_topic.scan_uploaded.id
  ack_deadline_seconds = 60
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.scan_dead_letter.id
    max_delivery_attempts = 3
  }
  retry_policy {
    minimum_backoff = "1s"
    maximum_backoff = "4s"
  }
}

resource "google_service_account" "pipeline" { account_id = "scan-pipeline" }

resource "google_storage_bucket_iam_member" "pipeline_rw" {
  bucket = google_storage_bucket.scans.name
  role   = "roles/storage.objectUser"
  member = "serviceAccount:${google_service_account.pipeline.email}"
}

resource "google_cloud_run_v2_service" "pipeline" {
  name     = "isono-pipeline"
  location = var.region
  template {
    service_account = google_service_account.pipeline.email
    containers {
      image = "us-docker.pkg.dev/${var.project_id}/demo/isono-health-demo:latest"
      env {
        name  = "SCAN_BUCKET"
        value = google_storage_bucket.scans.name
      }
    }
  }
}
