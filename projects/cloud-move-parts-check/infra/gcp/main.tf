terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "8.12.0"
    }
  }
}

provider "google" {
  project = var.project
  region  = var.region
}

variable "name" { default = "intake" }
variable "region" { default = "us-west1" }
variable "project" { default = "intake-example" }

variable "queue" {
  default = "managed"
  validation {
    condition     = contains(["managed", "nats"], var.queue)
    error_message = "This module has no Google Cloud resources for an EventBridge event bus."
  }
}

variable "database" {
  default = "managed"
  validation {
    condition     = contains(["managed", "cnpg"], var.database)
    error_message = "Unknown database."
  }
}

variable "signin" {
  default = "keycloak"
  validation {
    condition     = contains(["keycloak"], var.signin)
    error_message = "This module has no Google Cloud resources for a Cognito user pool."
  }
}

variable "grant" {
  default = "exact"
  validation {
    condition     = contains(["exact", "wildcard"], var.grant)
    error_message = "Unknown grant."
  }
}
