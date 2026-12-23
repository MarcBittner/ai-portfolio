terraform {
  required_version = ">= 1.7"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.42"
    }
  }
}

provider "azurerm" {
  features {}
}

data "azurerm_client_config" "current" {}

locals {
  regions = {
    primary   = "eastus2"
    secondary = "centralus"
  }
  app_regions = local.regions
  tags = {
    service             = "care-coordination"
    data_classification = "phi"
  }
}

variable "pagerduty_webhook_url" {
  type      = string
  sensitive = true
}

variable "sql_admin_group_object_id" {
  type = string
}

resource "azurerm_resource_group" "care" {
  for_each = local.regions
  name     = "rg-care-${each.value}"
  location = each.value
  tags     = local.tags
}
