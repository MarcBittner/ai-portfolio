terraform {
  required_version = ">= 1.11"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = var.region
}

module "cache" {
  source = "../../modules/elasticache-cluster"

  name                      = var.name
  vpc_id                    = var.vpc_id
  subnet_ids                = var.subnet_ids
  client_security_group_ids = var.client_security_group_ids
  node_type                 = var.node_type
  engine_version            = var.engine_version

  shards                     = var.shards
  replicas_per_shard         = var.replicas_per_shard
  automatic_failover_enabled = var.automatic_failover_enabled
  multi_az_enabled           = var.multi_az_enabled
  maxmemory_policy           = var.maxmemory_policy
  reserved_memory_percent    = var.reserved_memory_percent
  kms_key_id                 = var.kms_key_id
  review_auth                = var.review_auth
  review_password            = var.review_password

  tags = { service = "device-lookup", environment = "example" }
}

output "configuration_endpoint" {
  value = module.cache.configuration_endpoint
}
