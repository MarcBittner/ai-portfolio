variable "subnet_ids" {
  type = list(string)
}

variable "kms_key_arn" {
  type = string
}

variable "desired_node_size" {
  type    = number
  default = 6
}

variable "tags" {
  type = map(string)
}

resource "aws_eks_cluster" "main" {
  name     = "imaging-prod"
  version  = "1.30"
  role_arn = "arn:aws:iam::111122223333:role/imaging-eks"

  vpc_config {
    subnet_ids              = var.subnet_ids
    endpoint_private_access = true
    endpoint_public_access  = false
  }

  encryption_config {
    resources = ["secrets"]
    provider {
      key_arn = var.kms_key_arn
    }
  }

  enabled_cluster_log_types = ["api", "audit", "authenticator"]
  tags                      = var.tags
}

resource "aws_eks_node_group" "apps" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "apps"
  instance_type   = "m6i.xlarge"
  desired_size    = var.desired_node_size
  subnet_ids      = var.subnet_ids
  tags            = var.tags
}

resource "aws_cloudwatch_log_group" "eks" {
  name              = "/aws/eks/imaging-prod/cluster"
  retention_in_days = 90
  tags              = var.tags
}

output "cluster_name" {
  value = aws_eks_cluster.main.name
}

output "oidc_provider_arn" {
  value = "arn:aws:iam::111122223333:oidc-provider/oidc.eks.us-east-1.amazonaws.com/id/EXAMPLE"
}
