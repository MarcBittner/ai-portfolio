variable "cluster" { type = string }

data "aws_eks_cluster" "this" { name = var.cluster }
data "aws_eks_cluster_auth" "this" { name = var.cluster }

provider "kubernetes" {
  host                   = data.aws_eks_cluster.this.endpoint
  cluster_ca_certificate = base64decode(data.aws_eks_cluster.this.certificate_authority[0].data)
  token                  = data.aws_eks_cluster_auth.this.token
}

module "app" {
  source      = "../../modules/app"
  environment = "aws"
  image       = var.image
}

variable "image" { type = string }
