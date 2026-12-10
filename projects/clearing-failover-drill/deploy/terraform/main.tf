# Reference only: the demo never applies this.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = "us-east-1"
}

provider "aws" {
  alias  = "west"
  region = "us-west-2"
}

variable "private_subnets" {
  type = map(list(string))
}

variable "node_role_arn" {
  type = string
}

variable "cluster_role_arn" {
  type = string
}

resource "aws_rds_global_cluster" "clearing" {
  global_cluster_identifier = "clearing"
  engine                    = "aurora-postgresql"
  deletion_protection       = true
}

resource "aws_eks_cluster" "primary" {
  name     = "clearing-us-east-1"
  role_arn = var.cluster_role_arn
  vpc_config {
    subnet_ids = var.private_subnets["us-east-1"]
  }
}

resource "aws_eks_cluster" "standby" {
  provider = aws.west
  name     = "clearing-us-west-2"
  role_arn = var.cluster_role_arn
  vpc_config {
    subnet_ids = var.private_subnets["us-west-2"]
  }
}

resource "aws_eks_node_group" "standby" {
  provider        = aws.west
  cluster_name    = aws_eks_cluster.standby.name
  node_group_name = "clearing-api"
  node_role_arn   = var.node_role_arn
  subnet_ids      = var.private_subnets["us-west-2"]
  scaling_config {
    desired_size = 12
    min_size     = 12
    max_size     = 18
  }
}
