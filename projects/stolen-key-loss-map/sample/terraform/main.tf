terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

module "signing" {
  source  = "./modules/signing"
  account = var.account
  holders = var.holders
  slots   = var.slots
}

module "limits" {
  source     = "./modules/limits"
  redeem_cap = var.redeem_cap
}
