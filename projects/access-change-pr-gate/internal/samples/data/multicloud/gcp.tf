resource "google_project_iam_member" "ci" {
  project = "example-metrics"
  role    = "roles/editor"
  member  = "serviceAccount:ci@example-metrics.iam.gserviceaccount.com"
}

resource "google_storage_bucket_iam_member" "reports" {
  bucket = "example-reports"
  role   = "roles/storage.objectViewer"
  member = "allUsers"
}
