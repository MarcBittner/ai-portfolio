resource "azurerm_virtual_network" "signin" {
  name                = "vnet-signin-prod"
  resource_group_name = "rg-signin-prod"
  location            = var.location
  address_space       = ["10.20.0.0/16"]
}

resource "azurerm_subnet" "web" {
  name                 = "snet-web"
  resource_group_name  = "rg-signin-prod"
  virtual_network_name = azurerm_virtual_network.signin.name
  address_prefixes     = ["10.20.1.0/24"]

  delegation {
    name = "web"
    service_delegation {
      name = "Microsoft.Web/serverFarms"
    }
  }
}

resource "azurerm_subnet" "endpoints" {
  name                 = "snet-endpoints"
  resource_group_name  = "rg-signin-prod"
  virtual_network_name = azurerm_virtual_network.signin.name
  address_prefixes     = ["10.20.2.0/24"]
}

resource "azurerm_virtual_network_peering" "to_hub" {
  name                      = "peer-signin-to-hub"
  resource_group_name       = "rg-signin-prod"
  virtual_network_name      = azurerm_virtual_network.signin.name
  remote_virtual_network_id = var.hub_network_id
}

resource "azurerm_service_plan" "signin" {
  name                = "asp-signin-prod"
  resource_group_name = "rg-signin-prod"
  location            = var.location
  os_type             = "Linux"
  sku_name            = "P1v3"
}

resource "azurerm_linux_web_app" "signin" {
  name                      = "app-signin-prod"
  resource_group_name       = "rg-signin-prod"
  location                  = var.location
  service_plan_id           = azurerm_service_plan.signin.id
  virtual_network_subnet_id = azurerm_subnet.web.id
  https_only                = true

  identity {
    type = "SystemAssigned"
  }

  site_config {}
}
