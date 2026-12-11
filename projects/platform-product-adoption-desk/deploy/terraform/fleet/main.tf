terraform {
  required_version = ">= 1.6"
  required_providers {
    aws     = { source = "hashicorp/aws", version = "~> 5.0" }
    google  = { source = "hashicorp/google", version = "~> 6.0" }
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.0" }
  }
}

variable "aws_subnet_ids" { type = list(string) }
variable "gcp_project" { type = string }
variable "azure_resource_group" { type = string }

provider "aws" { region = "us-east-2" }
provider "google" { project = var.gcp_project }
provider "azurerm" {
  features {}
}

locals {
  version = "1.33"
  tags    = { owner = "platform", tier = "dev" }
}

module "eks_canary" {
  source             = "../modules/eks"
  name               = "orders-dev"
  kubernetes_version = local.version
  subnet_ids         = var.aws_subnet_ids
  tags               = local.tags
}

module "gke_canary" {
  source             = "../modules/gke"
  name               = "warehouse-dev"
  kubernetes_version = local.version
  project            = var.gcp_project
  region             = "us-central1"
  tags               = local.tags
}

module "aks_canary" {
  source              = "../modules/aks"
  name                = "transport-dev"
  kubernetes_version  = local.version
  resource_group_name = var.azure_resource_group
  location            = "eastus2"
  tags                = local.tags
}
