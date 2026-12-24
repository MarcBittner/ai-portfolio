terraform {
  required_providers {
    aws        = { source = "hashicorp/aws" }
    kubernetes = { source = "hashicorp/kubernetes" }
  }
}

# The plans are made offline from a written state file. No account is behind this.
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

variable "user_prefix" {
  type    = string
  default = "ingest"
}

variable "user_tags" {
  type    = map(string)
  default = {}
}

# This list and the partner list below come from sensors.auto.tfvars.json.
variable "sensors" {
  type = set(string)
}

variable "partner_sensors" {
  type = set(string)
}

module "partner" {
  source  = "./partner"
  sensors = var.partner_sensors
}
