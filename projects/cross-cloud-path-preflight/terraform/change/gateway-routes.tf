resource "azurerm_route_table" "gateway" {
  name                = "rt-gateway"
  resource_group_name = local.rg
  location            = local.loc
  route {
    name                   = "claims"
    address_prefix         = "10.20.0.0/16"
    next_hop_type          = "VirtualAppliance"
    next_hop_in_ip_address = "10.10.1.4"
  }
  route {
    name                   = "desktops"
    address_prefix         = "10.30.0.0/16"
    next_hop_type          = "VirtualAppliance"
    next_hop_in_ip_address = "10.10.1.4"
  }
  route {
    name                   = "acquired-office"
    address_prefix         = "10.60.64.0/18"
    next_hop_type          = "VirtualAppliance"
    next_hop_in_ip_address = "10.10.1.4"
  }
}
