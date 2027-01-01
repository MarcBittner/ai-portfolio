# Three node groups, one per zone, that carry the brokers. `make_plans.py` plans two changes of it.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws" }
  }
}

provider "aws" {
  region                      = "us-east-1"
  access_key                  = "invented"
  secret_key                  = "invented"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

variable "release_version" { type = string }
variable "instance_type" { type = string }

resource "aws_eks_node_group" "kafka" {
  for_each        = { "1a" = "subnet-0a11", "1b" = "subnet-0b22", "1c" = "subnet-0c33" }
  cluster_name    = "streams"
  node_group_name = "kafka-${each.key}"
  node_role_arn   = "arn:aws:iam::111122223333:role/streams-node"
  subnet_ids      = [each.value]
  version         = "1.34"
  release_version = var.release_version
  instance_types  = [var.instance_type]

  scaling_config {
    desired_size = 2
    min_size     = 2
    max_size     = 3
  }

  update_config {
    max_unavailable = 1
  }

  taint {
    key    = "dedicated"
    value  = "kafka"
    effect = "NO_SCHEDULE"
  }
}
