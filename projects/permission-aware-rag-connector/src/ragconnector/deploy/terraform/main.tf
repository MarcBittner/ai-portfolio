terraform {
  required_version = ">= 1.5"
  required_providers {
    helm = { source = "hashicorp/helm", version = "~> 2.14" }
  }
}

variable "kubeconfig" {
  type        = string
  description = "Path to the customer cluster's kubeconfig"
}

variable "image_repository" {
  type        = string
  description = "Registry inside the customer's network"
}

variable "model_gateway_url" {
  type    = string
  default = ""
}

variable "allowed_egress" {
  type    = list(string)
  default = []
}

provider "helm" {
  kubernetes {
    config_path = var.kubeconfig
  }
}

resource "helm_release" "connector" {
  name             = "rag-connector"
  chart            = "${path.module}/../chart"
  namespace        = "rag-connector"
  create_namespace = true
  atomic           = true

  values = [yamlencode({
    image           = { repository = var.image_repository }
    modelGatewayUrl = var.model_gateway_url
    allowedEgress   = var.allowed_egress
  })]
}
