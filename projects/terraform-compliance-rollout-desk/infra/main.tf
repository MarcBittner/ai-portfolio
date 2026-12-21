terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }

  backend "s3" {
    bucket         = "platform-tfstate-prod"
    key            = "imaging/platform.tfstate"
    region         = "us-east-1"
    encrypt        = true
    dynamodb_table = "platform-tfstate-lock"
  }
}

locals {
  environment = "prod"
  tags = {
    environment = local.environment
    owner       = "platform"
    compliance  = "hipaa-soc2-iso27001"
  }
}

module "network" {
  source = "./modules/network"
  vpc_id = var.vpc_id
  tags   = local.tags
}

module "data" {
  source = "./modules/data"
  tags   = local.tags
}

module "cluster" {
  source            = "./modules/cluster"
  subnet_ids        = var.private_subnet_ids
  kms_key_arn       = module.data.kms_key_arn
  desired_node_size = 6
  tags              = local.tags
}

module "iam" {
  source          = "./modules/iam"
  oidc_provider   = module.cluster.oidc_provider_arn
  deploy_role_arn = var.deploy_role_arn
  tags            = local.tags
}

module "delivery" {
  source            = "./modules/delivery"
  vpc_id            = var.vpc_id
  public_subnet_ids = var.public_subnet_ids
  blue_weight       = 100
  container_image   = var.container_image
  tags              = local.tags
}
