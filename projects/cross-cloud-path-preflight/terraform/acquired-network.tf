# The acquired office, as its former service provider built it. Imported, not yet connected.

resource "azurerm_virtual_network" "acquired" {
  name                = "vnet-acquired-office"
  resource_group_name = "rg-acquired"
  location            = local.loc
  address_space       = ["10.60.64.0/18"]
}

resource "azurerm_subnet" "acquired_servers" {
  name                 = "servers"
  resource_group_name  = "rg-acquired"
  virtual_network_name = azurerm_virtual_network.acquired.name
  address_prefixes     = ["10.60.80.0/24"]
}

resource "azurerm_subnet" "acquired_examiners" {
  name                 = "examiners"
  resource_group_name  = "rg-acquired"
  virtual_network_name = azurerm_virtual_network.acquired.name
  address_prefixes     = ["10.60.96.0/24"]
}
