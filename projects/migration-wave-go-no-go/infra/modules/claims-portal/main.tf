variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "image" {
  type = string
}

variable "proof_bucket" {
  type = string
}

resource "google_service_account" "portal" {
  project      = var.project
  account_id   = "claims-portal"
  display_name = "Damage claims portal"
}

resource "google_cloud_run_v2_service" "portal" {
  project  = var.project
  name     = "claims-portal"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  template {
    service_account = google_service_account.portal.email
    scaling {
      max_instance_count = 20
    }
    containers {
      image = var.image
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  project  = var.project
  location = var.region
  name     = google_cloud_run_v2_service.portal.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

module "front" {
  source  = "../public-front"
  project = var.project
  region  = var.region
  service = google_cloud_run_v2_service.portal.name
}

resource "google_storage_bucket_iam_member" "proof" {
  bucket = var.proof_bucket
  role   = "roles/storage.objectViewer"
  member = google_service_account.portal.member
}
