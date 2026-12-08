provider "kubernetes" {
  config_path = var.kubeconfig
}

variable "kubeconfig" { type = string }

module "app" {
  source      = "../../modules/app"
  environment = "onprem"
  image       = var.image
}

variable "image" { type = string }
