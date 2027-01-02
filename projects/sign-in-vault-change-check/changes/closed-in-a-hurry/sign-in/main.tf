terraform {
  required_version = ">= 1.9"

  # Made-up storage account for the state. Planning for the checks does not touch it.
  backend "azurerm" {
    resource_group_name  = "rg-signin-state"
    storage_account_name = "stsigninstate"
    container_name       = "tfstate"
    key                  = "sign-in.tfstate"
    use_azuread_auth     = true
  }
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "5.16.0"
    }
  }
}

provider "azurerm" {
  features {}
}
