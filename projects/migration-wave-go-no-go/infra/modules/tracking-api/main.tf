variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "image" {
  type = string
}

resource "google_service_account" "api" {
  project      = var.project
  account_id   = "tracking-api"
  display_name = "Public tracking"
}

resource "google_cloud_run_v2_service" "api" {
  project  = var.project
  name     = "tracking-api"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  template {
    service_account = google_service_account.api.email
    scaling {
      max_instance_count = 80
    }
    containers {
      image = var.image
    }
  }
}

resource "google_cloud_run_v2_service_iam_member" "public" {
  project  = var.project
  location = var.region
  name     = google_cloud_run_v2_service.api.name
  role     = "roles/run.invoker"
  member   = "allUsers"
}

resource "google_project_iam_member" "sql_client" {
  project = var.project
  role    = "roles/cloudsql.client"
  member  = google_service_account.api.member
}

module "front" {
  source  = "../public-front"
  project = var.project
  region  = var.region
  service = google_cloud_run_v2_service.api.name
}
