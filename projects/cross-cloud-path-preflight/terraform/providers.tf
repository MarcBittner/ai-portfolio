terraform {
  required_version = ">= 1.9"
  required_providers {
    aws     = { source = "hashicorp/aws", version = "5.80.0" }
    azurerm = { source = "hashicorp/azurerm", version = "4.14.0" }
  }
}

provider "azurerm" {
  features {}
  resource_provider_registrations = "none"
}

provider "aws" {
  region = "us-east-1"
}
