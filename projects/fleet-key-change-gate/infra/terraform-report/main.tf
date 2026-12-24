terraform {
  required_providers {
    aws        = { source = "hashicorp/aws" }
    kubernetes = { source = "hashicorp/kubernetes" }
    random     = { source = "hashicorp/random" }
  }
}

provider "aws" {
  region                      = "us-gov-west-1"
  access_key                  = "offline"
  secret_key                  = "offline"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_region_validation      = true
  skip_requesting_account_id  = true
}

provider "kubernetes" {
  host = "https://127.0.0.1:1"
}

variable "password_round" {
  type    = string
  default = "2026-1"
}

resource "random_password" "report_db" {
  length  = 32
  keepers = { round = var.password_round }
}

resource "aws_secretsmanager_secret" "report_db" {
  name = "evidence/report-db"
}

resource "aws_secretsmanager_secret_version" "report_db" {
  secret_id     = aws_secretsmanager_secret.report_db.id
  secret_string = random_password.report_db.result
}

resource "kubernetes_deployment_v1" "report" {
  metadata {
    name      = "report"
    namespace = "evidence"
  }
  spec {
    replicas = 2
    selector {
      match_labels = { app = "report" }
    }
    template {
      metadata {
        labels      = { app = "report" }
        annotations = { "evidence/secret-version" = aws_secretsmanager_secret_version.report_db.version_id }
      }
      spec {
        container {
          name  = "report"
          image = "registry.example.internal/report:1.0.0"
          env {
            name  = "DB_SECRET"
            value = aws_secretsmanager_secret.report_db.arn
          }
        }
      }
    }
  }
}
