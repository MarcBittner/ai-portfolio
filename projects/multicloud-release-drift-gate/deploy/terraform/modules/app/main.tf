terraform {
  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.30"
    }
  }
}

variable "image" { type = string }
variable "environment" { type = string }
variable "replicas" {
  type    = number
  default = 3
}
variable "memory_limit" {
  type    = string
  default = "512Mi"
}

resource "kubernetes_namespace" "app" {
  metadata {
    name = "orchestrator"
    labels = {
      environment                          = var.environment
      "pod-security.kubernetes.io/enforce" = "restricted"
    }
  }
}

resource "kubernetes_deployment" "api" {
  metadata {
    name      = "api"
    namespace = kubernetes_namespace.app.metadata[0].name
  }
  wait_for_rollout = false

  spec {
    replicas = var.replicas
    selector { match_labels = { app = "api" } }
    template {
      metadata { labels = { app = "api" } }
      spec {
        automount_service_account_token = false
        security_context {
          run_as_non_root = true
          run_as_user     = 10001
          seccomp_profile { type = "RuntimeDefault" }
        }
        container {
          name  = "api"
          image = var.image
          security_context {
            run_as_non_root            = true
            allow_privilege_escalation = false
            read_only_root_filesystem  = true
            capabilities { drop = ["ALL"] }
          }
          resources {
            requests = { cpu = "100m", memory = "256Mi" }
            limits   = { memory = var.memory_limit }
          }
          readiness_probe {
            http_get {
              path = "/health"
              port = 8080
            }
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "api" {
  metadata {
    name      = "api"
    namespace = kubernetes_namespace.app.metadata[0].name
  }
  spec {
    type     = "ClusterIP"
    selector = { app = "api" }
    port {
      port        = 80
      target_port = 8080
    }
  }
}
