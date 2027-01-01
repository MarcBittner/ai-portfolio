locals {
  app = "serviceAccount:${var.name}-app@${var.project}.iam.gserviceaccount.com"
}

resource "google_service_account" "access_app" {
  account_id = "${var.name}-app"
}

resource "google_service_account_iam_member" "access_app" {
  service_account_id = "projects/${var.project}/serviceAccounts/${var.name}-app@${var.project}.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:${var.project}.svc.id.goog[${var.name}/app]"
  depends_on         = [google_service_account.access_app]
}

resource "google_storage_bucket_iam_member" "access_files" {
  bucket = google_storage_bucket.files.name
  role   = "roles/storage.objectUser"
  member = local.app
}

resource "google_secret_manager_secret_iam_member" "access_secret" {
  secret_id = google_secret_manager_secret.secret.secret_id
  role      = "roles/secretmanager.secretAccessor"
  member    = local.app
}

resource "google_pubsub_topic_iam_member" "access_queue_send" {
  count  = var.queue == "managed" ? 1 : 0
  topic  = google_pubsub_topic.queue_jobs[0].name
  role   = "roles/pubsub.publisher"
  member = local.app
}

resource "google_pubsub_subscription_iam_member" "access_queue_read" {
  count        = var.queue == "managed" ? 1 : 0
  subscription = google_pubsub_subscription.queue_jobs[0].name
  role         = "roles/pubsub.subscriber"
  member       = local.app
}

# Cloud SQL rights are granted on the project.
resource "google_project_iam_member" "access_database" {
  for_each = toset(var.database == "managed" ? ["roles/cloudsql.client", "roles/cloudsql.instanceUser"] : [])
  project  = var.project
  role     = each.value
  member   = local.app
}

resource "google_project_iam_member" "access_broad" {
  count   = var.grant == "wildcard" ? 1 : 0
  project = var.project
  role    = "roles/editor"
  member  = local.app
}
