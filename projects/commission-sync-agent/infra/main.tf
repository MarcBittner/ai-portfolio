# Target layout on Google Cloud. Not applied: the live demo runs as one container elsewhere.
terraform {
  required_version = ">= 1.7"
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project" { type = string }
variable "region" {
  type    = string
  default = "us-east1"
}
variable "image" { type = string }

provider "google" {
  project = var.project
  region  = var.region
}

resource "google_service_account" "sync" { account_id = "commission-sync" }

resource "google_secret_manager_secret" "webhook_key" {
  secret_id = "webhook-signing-key"
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "read" {
  secret_id = google_secret_manager_secret.webhook_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.sync.email}"
}

resource "google_cloud_run_v2_service" "sync" {
  name     = "commission-sync"
  location = var.region
  ingress  = "INGRESS_TRAFFIC_INTERNAL_LOAD_BALANCER"
  template {
    service_account = google_service_account.sync.email
    containers {
      image = var.image
      env {
        name = "WEBHOOK_KEY"
        value_source {
          secret_key_ref {
            secret  = google_secret_manager_secret.webhook_key.secret_id
            version = "latest"
          }
        }
      }
    }
  }
  # The release pipeline owns image and traffic so a canary is not undone by the next apply.
  lifecycle { ignore_changes = [template[0].containers[0].image, traffic] }
}

resource "google_pubsub_topic" "deals" { name = "deal-events" }
resource "google_pubsub_topic" "dead" { name = "deal-events-dead" }

resource "google_service_account" "push" { account_id = "deal-events-push" }

resource "google_cloud_run_v2_service_iam_member" "push" {
  name     = google_cloud_run_v2_service.sync.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.push.email}"
}

# Dead-lettering also needs publisher and subscriber grants for the Pub/Sub service agent.
resource "google_pubsub_subscription" "push" {
  name  = "deal-events-push"
  topic = google_pubsub_topic.deals.id
  push_config {
    push_endpoint = "${google_cloud_run_v2_service.sync.uri}/webhooks/transactions"
    oidc_token { service_account_email = google_service_account.push.email }
  }
  retry_policy {
    minimum_backoff = "10s"
    maximum_backoff = "600s"
  }
  dead_letter_policy {
    dead_letter_topic     = google_pubsub_topic.dead.id
    max_delivery_attempts = 5
  }
}

resource "google_compute_security_policy" "edge" {
  name = "commission-sync-edge"
  rule {
    action   = "throttle"
    priority = 1000
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
    rate_limit_options {
      conform_action = "allow"
      exceed_action  = "deny(429)"
      enforce_on_key = "IP"
      rate_limit_threshold {
        count        = 300
        interval_sec = 60
      }
    }
  }
  rule {
    action   = "allow"
    priority = 2147483647
    match {
      versioned_expr = "SRC_IPS_V1"
      config { src_ip_ranges = ["*"] }
    }
  }
}
