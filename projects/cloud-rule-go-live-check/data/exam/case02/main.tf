terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

provider "aws" {
  region                      = "eu-west-1"
  access_key                  = "x"
  secret_key                  = "x"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

locals {
  buckets = {
    uploads    = { shared = false }
    thumbnails = { shared = true }
    archive    = { shared = false }
  }
}

module "store" {
  source   = "./modules/store"
  for_each = local.buckets

  name   = "qm-media-${each.key}"
  shared = each.value.shared
}
