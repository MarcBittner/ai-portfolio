terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}

provider "aws" {
  region                      = "us-east-1"
  skip_credentials_validation = var.offline
  skip_requesting_account_id  = var.offline
  skip_metadata_api_check     = var.offline
  skip_region_validation      = var.offline
}

variable "offline" {
  description = "Plan without an AWS account (CI policy checks only)."
  type        = bool
  default     = false
}

variable "vpc_id" {
  type    = string
  default = "vpc-0example"
}

variable "subnet_ids" {
  type    = list(string)
  default = ["subnet-0examplea", "subnet-0exampleb"]
}

locals {
  services = {
    order-intake    = { port = 8001, replicas = 3 }
    scheduling      = { port = 8002, replicas = 3 }
    imaging-gateway = { port = 8003, replicas = 2 }
    report-delivery = { port = 8004, replicas = 4 }
  }
}

module "service" {
  source   = "./modules/service"
  for_each = local.services

  name   = each.key
  port   = each.value.port
  vpc_id = var.vpc_id
}

module "orders_db" {
  source     = "./modules/database"
  name       = "orders"
  subnet_ids = var.subnet_ids
}

module "reports" {
  source = "./modules/phi_bucket"
  name   = "imaging-pathway-reports"
}
