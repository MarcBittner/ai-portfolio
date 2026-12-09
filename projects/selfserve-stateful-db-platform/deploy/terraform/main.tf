terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.region
}

variable "cluster_name" { type = string }
variable "region" { type = string }
variable "instance_type" { type = string }
variable "node_count" { type = number }
variable "zones" { type = list(string) }
variable "disk_gb" { type = number }
variable "team" { type = string }
variable "environment" { type = string }
variable "eks_cluster_name" {
  type    = string
  default = "platform-databases"
}

data "aws_subnets" "private" {
  filter {
    name   = "availability-zone"
    values = var.zones
  }
  tags = { tier = "private" }
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "node" {
  name               = "${var.cluster_name}-db-node"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

resource "aws_iam_role_policy_attachment" "node" {
  for_each   = toset(["AmazonEKSWorkerNodePolicy", "AmazonEKS_CNI_Policy", "AmazonEC2ContainerRegistryReadOnly"])
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws:iam::aws:policy/${each.value}"
}

resource "aws_launch_template" "node" {
  name_prefix = "${var.cluster_name}-"
  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size = 100
      encrypted   = true
    }
  }
  metadata_options {
    http_tokens = "required"
  }
}

resource "aws_eks_node_group" "db" {
  cluster_name    = var.eks_cluster_name
  node_group_name = var.cluster_name
  node_role_arn   = aws_iam_role.node.arn
  subnet_ids      = data.aws_subnets.private.ids
  instance_types  = [var.instance_type]

  scaling_config {
    desired_size = var.node_count
    min_size     = var.node_count
    max_size     = var.node_count + 1
  }

  update_config {
    max_unavailable = 1
  }

  launch_template {
    id      = aws_launch_template.node.id
    version = aws_launch_template.node.latest_version
  }

  taint {
    key    = "dedicated"
    value  = "database"
    effect = "NO_SCHEDULE"
  }

  labels = { team = var.team, environment = var.environment }

  depends_on = [aws_iam_role_policy_attachment.node]
}

resource "aws_s3_bucket" "backups" {
  bucket_prefix = "${substr(var.cluster_name, 0, 28)}-bak-"
  tags          = { team = var.team, environment = var.environment, data_disk_gb = var.disk_gb }
}

resource "aws_s3_bucket_public_access_block" "backups" {
  bucket                  = aws_s3_bucket.backups.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
