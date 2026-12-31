resource "google_storage_bucket" "recordings" {
  name                        = "example-class-recordings"
  location                    = "US"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

resource "google_storage_bucket_iam_member" "app_reads_recordings" {
  bucket = google_storage_bucket.recordings.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:app@example-learning-prod.iam.gserviceaccount.com"
}

resource "google_logging_project_sink" "audit" {
  name        = "audit-logs-to-archive"
  destination = "storage.googleapis.com/example-audit-archive"
  filter      = "logName:\"cloudaudit.googleapis.com\""
}

resource "google_compute_firewall" "admin_ssh" {
  name          = "admin-ssh"
  network       = "default"
  source_ranges = ["35.235.240.0/20"]

  allow {
    protocol = "tcp"
    ports    = ["22"]
  }
}

resource "google_project_iam_member" "contractor" {
  project = "example-learning-prod"
  role    = "roles/logging.viewer"
  member  = "user:contractor@example.com"

  condition {
    title      = "contract-ends"
    expression = "request.time < timestamp(\"2027-03-31T00:00:00Z\")"
  }
}
