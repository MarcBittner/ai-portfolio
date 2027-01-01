# Hub, claims and virtual desktop networks, with one firewall between them.

locals {
  rg  = "rg-network-prod"
  loc = "eastus2"
}

resource "azurerm_virtual_network" "hub" {
  name                = "vnet-hub"
  resource_group_name = local.rg
  location            = local.loc
  address_space       = ["10.10.0.0/16"]
}

resource "azurerm_virtual_network" "claims" {
  name                = "vnet-claims"
  resource_group_name = local.rg
  location            = local.loc
  address_space       = ["10.20.0.0/16"]
}

resource "azurerm_virtual_network" "desktops" {
  name                = "vnet-desktops"
  resource_group_name = local.rg
  location            = local.loc
  address_space       = ["10.30.0.0/16"]
}

resource "azurerm_subnet" "hub_gateway" {
  name                 = "GatewaySubnet"
  resource_group_name  = local.rg
  virtual_network_name = azurerm_virtual_network.hub.name
  address_prefixes     = ["10.10.0.0/24"]
}

resource "azurerm_subnet" "hub_firewall" {
  name                 = "AzureFirewallSubnet"
  resource_group_name  = local.rg
  virtual_network_name = azurerm_virtual_network.hub.name
  address_prefixes     = ["10.10.1.0/24"]
}

resource "azurerm_subnet" "hub_resolver" {
  name                 = "snet-dns-inbound"
  resource_group_name  = local.rg
  virtual_network_name = azurerm_virtual_network.hub.name
  address_prefixes     = ["10.10.2.0/28"]
  delegation {
    name = "resolver"
    service_delegation {
      name    = "Microsoft.Network/dnsResolvers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "claims_app" {
  name                 = "snet-claims-app"
  resource_group_name  = local.rg
  virtual_network_name = azurerm_virtual_network.claims.name
  address_prefixes     = ["10.20.1.0/24"]
}

resource "azurerm_subnet" "claims_private" {
  name                 = "snet-claims-private-endpoints"
  resource_group_name  = local.rg
  virtual_network_name = azurerm_virtual_network.claims.name
  address_prefixes     = ["10.20.2.0/24"]

  # Routes only: without it, private endpoint traffic from AWS would go around the firewall.
  private_endpoint_network_policies = "RouteTableEnabled"
}

resource "azurerm_subnet" "desktops" {
  name                 = "snet-avd-hosts"
  resource_group_name  = local.rg
  virtual_network_name = azurerm_virtual_network.desktops.name
  address_prefixes     = ["10.30.1.0/24"]
}

# Peering: spokes use the hub's VPN gateway and accept traffic the firewall forwards.

resource "azurerm_virtual_network_peering" "hub_to_claims" {
  name                      = "hub-to-claims"
  resource_group_name       = local.rg
  virtual_network_name      = azurerm_virtual_network.hub.name
  remote_virtual_network_id = azurerm_virtual_network.claims.id
  allow_forwarded_traffic   = true
  allow_gateway_transit     = true
}

resource "azurerm_virtual_network_peering" "claims_to_hub" {
  name                      = "claims-to-hub"
  resource_group_name       = local.rg
  virtual_network_name      = azurerm_virtual_network.claims.name
  remote_virtual_network_id = azurerm_virtual_network.hub.id
  allow_forwarded_traffic   = true
  use_remote_gateways       = true
}

resource "azurerm_virtual_network_peering" "hub_to_desktops" {
  name                      = "hub-to-desktops"
  resource_group_name       = local.rg
  virtual_network_name      = azurerm_virtual_network.hub.name
  remote_virtual_network_id = azurerm_virtual_network.desktops.id
  allow_forwarded_traffic   = true
  allow_gateway_transit     = true
}

resource "azurerm_virtual_network_peering" "desktops_to_hub" {
  name                      = "desktops-to-hub"
  resource_group_name       = local.rg
  virtual_network_name      = azurerm_virtual_network.desktops.name
  remote_virtual_network_id = azurerm_virtual_network.hub.id
  allow_forwarded_traffic   = true
  use_remote_gateways       = true
}

# Firewall

resource "azurerm_public_ip" "firewall" {
  name                = "pip-firewall"
  resource_group_name = local.rg
  location            = local.loc
  allocation_method   = "Static"
}

resource "azurerm_firewall_policy" "hub" {
  name                = "afwp-hub"
  resource_group_name = local.rg
  location            = local.loc
}

resource "azurerm_firewall" "hub" {
  name                = "afw-hub"
  resource_group_name = local.rg
  location            = local.loc
  sku_name            = "AZFW_VNet"
  sku_tier            = "Standard"
  firewall_policy_id  = azurerm_firewall_policy.hub.id
  ip_configuration {
    name                 = "primary"
    subnet_id            = azurerm_subnet.hub_firewall.id
    public_ip_address_id = azurerm_public_ip.firewall.id
  }
}

resource "azurerm_firewall_policy_rule_collection_group" "base" {
  name               = "rcg-base"
  firewall_policy_id = azurerm_firewall_policy.hub.id
  priority           = 200

  network_rule_collection {
    name     = "between-networks"
    priority = 200
    action   = "Allow"

    rule {
      name                  = "desktops-to-claims-app"
      protocols             = ["TCP"]
      source_addresses      = ["10.30.1.0/24"]
      destination_addresses = ["10.20.1.0/24"]
      destination_ports     = ["443"]
    }
    rule {
      name                  = "desktops-to-file-intake"
      protocols             = ["TCP"]
      source_addresses      = ["10.30.1.0/24"]
      destination_addresses = ["10.70.1.0/24"]
      destination_ports     = ["22"]
    }
    rule {
      name                  = "contact-center-to-claims-app"
      protocols             = ["TCP"]
      source_addresses      = ["10.60.0.0/16"]
      destination_addresses = ["10.20.1.0/24"]
      destination_ports     = ["443"]
    }
    rule {
      name                  = "claims-app-to-contact-center"
      protocols             = ["TCP"]
      source_addresses      = ["10.20.1.0/24"]
      destination_addresses = ["10.60.0.0/16"]
      destination_ports     = ["443"]
    }
    rule {
      name                  = "file-intake-to-claims-database"
      protocols             = ["TCP"]
      source_addresses      = ["10.70.1.0/24"]
      destination_addresses = ["10.20.2.0/24"]
      destination_ports     = ["1433"]
    }
  }
}

# Routes: spokes send everything to the firewall.

resource "azurerm_route_table" "spokes" {
  name                = "rt-spokes"
  resource_group_name = local.rg
  location            = local.loc
  route {
    name                   = "default-to-firewall"
    address_prefix         = "0.0.0.0/0"
    next_hop_type          = "VirtualAppliance"
    next_hop_in_ip_address = "10.10.1.4"
  }
  bgp_route_propagation_enabled = false
}

resource "azurerm_subnet_route_table_association" "claims_app" {
  subnet_id      = azurerm_subnet.claims_app.id
  route_table_id = azurerm_route_table.spokes.id
}

resource "azurerm_subnet_route_table_association" "desktops" {
  subnet_id      = azurerm_subnet.desktops.id
  route_table_id = azurerm_route_table.spokes.id
}

resource "azurerm_route_table" "firewall" {
  name                = "rt-firewall"
  resource_group_name = local.rg
  location            = local.loc
  route {
    name           = "internet"
    address_prefix = "0.0.0.0/0"
    next_hop_type  = "Internet"
  }
}

resource "azurerm_subnet_route_table_association" "firewall" {
  subnet_id      = azurerm_subnet.hub_firewall.id
  route_table_id = azurerm_route_table.firewall.id
}

resource "azurerm_subnet_route_table_association" "gateway" {
  subnet_id      = azurerm_subnet.hub_gateway.id
  route_table_id = azurerm_route_table.gateway.id
}

# Security groups on the claims subnets

resource "azurerm_network_security_group" "claims_app" {
  name                = "nsg-claims-app"
  resource_group_name = local.rg
  location            = local.loc
}

resource "azurerm_subnet_network_security_group_association" "claims_app" {
  subnet_id                 = azurerm_subnet.claims_app.id
  network_security_group_id = azurerm_network_security_group.claims_app.id
}

resource "azurerm_network_security_rule" "claims_app_https" {
  name                        = "allow-https-from-known-networks"
  resource_group_name         = local.rg
  network_security_group_name = azurerm_network_security_group.claims_app.name
  priority                    = 200
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefixes     = ["10.30.1.0/24", "10.60.0.0/16"]
  destination_address_prefix  = "10.20.1.0/24"
}

resource "azurerm_network_security_rule" "claims_app_deny" {
  name                        = "deny-other-inbound"
  resource_group_name         = local.rg
  network_security_group_name = azurerm_network_security_group.claims_app.name
  priority                    = 4096
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "*"
  destination_address_prefix  = "*"
}

resource "azurerm_network_security_group" "claims_private" {
  name                = "nsg-claims-private-endpoints"
  resource_group_name = local.rg
  location            = local.loc
}

resource "azurerm_subnet_network_security_group_association" "claims_private" {
  subnet_id                 = azurerm_subnet.claims_private.id
  network_security_group_id = azurerm_network_security_group.claims_private.id
}

resource "azurerm_network_security_rule" "claims_private_sql" {
  name                        = "allow-sql-from-app-and-intake"
  resource_group_name         = local.rg
  network_security_group_name = azurerm_network_security_group.claims_private.name
  priority                    = 200
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "1433"
  source_address_prefixes     = ["10.20.1.0/24", "10.70.1.0/24"]
  destination_address_prefix  = "10.20.2.0/24"
}

resource "azurerm_network_security_rule" "claims_private_deny" {
  name                        = "deny-other-inbound"
  resource_group_name         = local.rg
  network_security_group_name = azurerm_network_security_group.claims_private.name
  priority                    = 4096
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "*"
  destination_address_prefix  = "*"
}

# Claims database: reached only through a private endpoint

resource "azurerm_private_endpoint" "claims_sql" {
  name                = "pe-claims-sql"
  resource_group_name = local.rg
  location            = local.loc
  subnet_id           = azurerm_subnet.claims_private.id
  private_service_connection {
    name                           = "claims-sql"
    private_connection_resource_id = "/subscriptions/00000000-0000-0000-0000-000000000001/resourceGroups/rg-claims-prod/providers/Microsoft.Sql/servers/claims-prod"
    subresource_names              = ["sqlServer"]
    is_manual_connection           = false
  }
  ip_configuration {
    name               = "sql"
    private_ip_address = "10.20.2.10"
    subresource_name   = "sqlServer"
  }
  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.sql.id]
  }
}

# Names

resource "azurerm_private_dns_zone" "sql" {
  name                = "privatelink.database.windows.net"
  resource_group_name = local.rg
}

resource "azurerm_private_dns_zone" "claims" {
  name                = "claims.internal"
  resource_group_name = local.rg
}

resource "azurerm_private_dns_a_record" "claims_api" {
  name                = "api"
  zone_name           = azurerm_private_dns_zone.claims.name
  resource_group_name = local.rg
  ttl                 = 300
  records             = ["10.20.1.10"]
}

resource "azurerm_private_dns_zone_virtual_network_link" "sql_hub" {
  name                  = "link-hub"
  resource_group_name   = local.rg
  private_dns_zone_name = azurerm_private_dns_zone.sql.name
  virtual_network_id    = azurerm_virtual_network.hub.id
}

resource "azurerm_private_dns_zone_virtual_network_link" "sql_claims" {
  name                  = "link-claims"
  resource_group_name   = local.rg
  private_dns_zone_name = azurerm_private_dns_zone.sql.name
  virtual_network_id    = azurerm_virtual_network.claims.id
}

resource "azurerm_private_dns_zone_virtual_network_link" "claims_hub" {
  name                  = "link-hub"
  resource_group_name   = local.rg
  private_dns_zone_name = azurerm_private_dns_zone.claims.name
  virtual_network_id    = azurerm_virtual_network.hub.id
}

resource "azurerm_private_dns_zone_virtual_network_link" "claims_desktops" {
  name                  = "link-desktops"
  resource_group_name   = local.rg
  private_dns_zone_name = azurerm_private_dns_zone.claims.name
  virtual_network_id    = azurerm_virtual_network.desktops.id
}

resource "azurerm_private_dns_resolver" "hub" {
  name                = "dnspr-hub"
  resource_group_name = local.rg
  location            = local.loc
  virtual_network_id  = azurerm_virtual_network.hub.id
}

resource "azurerm_private_dns_resolver_inbound_endpoint" "hub" {
  name                    = "inbound"
  private_dns_resolver_id = azurerm_private_dns_resolver.hub.id
  location                = local.loc
  ip_configurations {
    private_ip_allocation_method = "Static"
    private_ip_address           = "10.10.2.4"
    subnet_id                    = azurerm_subnet.hub_resolver.id
  }
}

# VPN to AWS

resource "azurerm_public_ip" "gateway" {
  name                = "pip-gateway"
  resource_group_name = local.rg
  location            = local.loc
  allocation_method   = "Static"
}

resource "azurerm_virtual_network_gateway" "hub" {
  name                = "vgw-hub"
  resource_group_name = local.rg
  location            = local.loc
  type                = "Vpn"
  vpn_type            = "RouteBased"
  sku                 = "VpnGw2AZ"
  ip_configuration {
    name                 = "primary"
    subnet_id            = azurerm_subnet.hub_gateway.id
    public_ip_address_id = azurerm_public_ip.gateway.id
  }
}

resource "azurerm_local_network_gateway" "aws" {
  name                = "lng-aws"
  resource_group_name = local.rg
  location            = local.loc
  gateway_address     = aws_vpn_connection.azure.tunnel1_address
  address_space       = ["10.60.0.0/16", "10.70.0.0/16"]
}

resource "azurerm_virtual_network_gateway_connection" "aws" {
  name                       = "cn-aws"
  resource_group_name        = local.rg
  location                   = local.loc
  type                       = "IPsec"
  virtual_network_gateway_id = azurerm_virtual_network_gateway.hub.id
  local_network_gateway_id   = azurerm_local_network_gateway.aws.id
  shared_key                 = var.vpn_shared_key
}

variable "vpn_shared_key" {
  type      = string
  sensitive = true
}
