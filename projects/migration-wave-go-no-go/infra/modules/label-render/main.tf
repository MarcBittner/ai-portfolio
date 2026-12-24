variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "image" {
  type = string
}

variable "signer_scope" {
  type = string
}

variable "address_sync_email" {
  type = string
}

resource "google_service_account" "render" {
  project      = var.project
  account_id   = "label-render"
  display_name = "Label rendering"
}

resource "google_cloud_run_v2_service" "render" {
  project  = var.project
  name     = "label-render"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"
  template {
    service_account = google_service_account.render.email
    scaling {
      max_instance_count = 10
    }
    containers {
      image = var.image
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  project  = var.project
  location = var.region
  name     = google_cloud_run_v2_service.render.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_storage_bucket" "templates" {
  project                     = var.project
  name                        = "parcel-label-templates"
  location                    = "US-WEST1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels = {
    data_class = "internal"
  }
}

resource "google_storage_bucket_iam_member" "templates" {
  bucket = google_storage_bucket.templates.name
  role   = "roles/storage.objectUser"
  member = google_service_account.render.member
}

# Signed download links need signBlob on one service account. Three ways it has been granted:

resource "google_project_iam_member" "signer" {
  count   = var.signer_scope == "project" ? 1 : 0
  project = var.project
  role    = "roles/iam.serviceAccountTokenCreator"
  member  = google_service_account.render.member
}

resource "google_service_account_iam_member" "signer_sync" {
  count              = var.signer_scope == "address-sync" ? 1 : 0
  service_account_id = "projects/${var.project}/serviceAccounts/${var.address_sync_email}"
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = google_service_account.render.member
}

resource "google_service_account_iam_member" "signer_self" {
  count              = var.signer_scope == "self" ? 1 : 0
  service_account_id = "projects/${var.project}/serviceAccounts/${google_service_account.render.email}"
  role               = "roles/iam.serviceAccountTokenCreator"
  member             = google_service_account.render.member
}
