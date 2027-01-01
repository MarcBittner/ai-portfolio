terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

# The plan is computed with no account: nothing is asked of AWS.
provider "aws" {
  region                      = var.region
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
  skip_region_validation      = true
}

variable "name" { default = "intake" }
variable "region" { default = "us-west-2" }
# Placeholder account number, as used in AWS's own examples.
variable "account" { default = "111122223333" }

variable "queue" {
  default = "managed"
  validation {
    condition     = contains(["managed", "nats", "eventbridge"], var.queue)
    error_message = "Unknown queue."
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
    condition     = contains(["keycloak", "cognito"], var.signin)
    error_message = "Unknown sign-in."
  }
}

variable "grant" {
  default = "exact"
  validation {
    condition     = contains(["exact", "wildcard"], var.grant)
    error_message = "Unknown grant."
  }
}
