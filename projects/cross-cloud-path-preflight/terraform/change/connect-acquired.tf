# The change under review: connect the acquired office to the hub.

resource "azurerm_virtual_network_peering" "hub_to_acquired" {
  name                      = "hub-to-acquired"
  resource_group_name       = local.rg
  virtual_network_name      = azurerm_virtual_network.hub.name
  remote_virtual_network_id = azurerm_virtual_network.acquired.id
  allow_forwarded_traffic   = true
  allow_gateway_transit     = true
}

resource "azurerm_virtual_network_peering" "acquired_to_hub" {
  name                      = "acquired-to-hub"
  resource_group_name       = "rg-acquired"
  virtual_network_name      = azurerm_virtual_network.acquired.name
  remote_virtual_network_id = azurerm_virtual_network.hub.id
  allow_forwarded_traffic   = true
  use_remote_gateways       = true
}

resource "azurerm_subnet_route_table_association" "acquired_servers" {
  subnet_id      = azurerm_subnet.acquired_servers.id
  route_table_id = azurerm_route_table.spokes.id
}

resource "azurerm_subnet_route_table_association" "acquired_examiners" {
  subnet_id      = azurerm_subnet.acquired_examiners.id
  route_table_id = azurerm_route_table.spokes.id
}

resource "azurerm_firewall_policy_rule_collection_group" "acquired" {
  name               = "rcg-acquired-office"
  firewall_policy_id = azurerm_firewall_policy.hub.id
  priority           = 300

  network_rule_collection {
    name     = "acquired-office"
    priority = 200
    action   = "Allow"

    rule {
      name                  = "office-to-claims"
      protocols             = ["TCP"]
      source_addresses      = ["10.60.64.0/18"]
      destination_addresses = ["10.20.0.0/16"]
      destination_ports     = ["443", "1433"]
    }
    rule {
      name                  = "examiners-to-file-intake"
      protocols             = ["TCP"]
      source_addresses      = ["10.60.96.0/24"]
      destination_addresses = ["10.70.1.0/24"]
      destination_ports     = ["22"]
    }
  }
}

# Meant to keep the office away from the claims database.
resource "azurerm_network_security_rule" "claims_private_deny_acquired" {
  name                        = "deny-acquired-office"
  resource_group_name         = local.rg
  network_security_group_name = azurerm_network_security_group.claims_private.name
  priority                    = 300
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "10.60.64.0/18"
  destination_address_prefix  = "*"
}

resource "aws_ec2_transit_gateway_route" "acquired" {
  destination_cidr_block         = "10.60.64.0/18"
  transit_gateway_attachment_id  = aws_vpn_connection.azure.transit_gateway_attachment_id
  transit_gateway_route_table_id = aws_ec2_transit_gateway.main.association_default_route_table_id
}

resource "aws_vpc_security_group_ingress_rule" "intake_acquired" {
  security_group_id = aws_security_group.intake.id
  cidr_ipv4         = "10.60.96.0/24"
  ip_protocol       = "tcp"
  from_port         = 22
  to_port           = 22
}
