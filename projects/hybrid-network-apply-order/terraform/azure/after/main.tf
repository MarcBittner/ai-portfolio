terraform {
  required_providers {
    azurerm = { source = "hashicorp/azurerm" }
  }
}

provider "azurerm" {
  features {}
  subscription_id                 = "00000000-0000-0000-0000-000000000000"
  resource_provider_registrations = "none"
}

variable "aws_tunnel_address" {
  description = "Outside address of the AWS end of the new tunnel, known once AWS has made it"
  type        = string
  default     = "203.0.113.1"
}

variable "tunnel_key" {
  type      = string
  sensitive = true
  default   = "set-from-the-vault"
}

resource "azurerm_resource_group" "net" {
  name     = "rg-network"
  location = "eastus"
}

resource "azurerm_virtual_network" "apps" {
  name                = "vnet-apps"
  resource_group_name = azurerm_resource_group.net.name
  location            = azurerm_resource_group.net.location
  address_space       = ["10.30.0.0/16"]
}

resource "azurerm_subnet" "web" {
  name                 = "web"
  resource_group_name  = azurerm_resource_group.net.name
  virtual_network_name = azurerm_virtual_network.apps.name
  address_prefixes     = ["10.30.1.0/24"]
}

resource "azurerm_subnet" "gateway" {
  name                 = "GatewaySubnet"
  resource_group_name  = azurerm_resource_group.net.name
  virtual_network_name = azurerm_virtual_network.apps.name
  address_prefixes     = ["10.30.255.0/27"]
}

resource "azurerm_public_ip" "gateway" {
  name                = "pip-vpn"
  resource_group_name = azurerm_resource_group.net.name
  location            = azurerm_resource_group.net.location
  allocation_method   = "Static"
}

resource "azurerm_virtual_network_gateway" "vpn" {
  name                = "vgw-apps"
  resource_group_name = azurerm_resource_group.net.name
  location            = azurerm_resource_group.net.location
  type                = "Vpn"
  sku                 = "VpnGw1AZ"

  ip_configuration {
    name                          = "gateway"
    public_ip_address_id          = azurerm_public_ip.gateway.id
    private_ip_address_allocation = "Dynamic"
    subnet_id                     = azurerm_subnet.gateway.id
  }
}

resource "azurerm_virtual_network_gateway_connection" "dc" {
  name                       = "cn-dc"
  resource_group_name        = azurerm_resource_group.net.name
  location                   = azurerm_resource_group.net.location
  type                       = "IPsec"
  virtual_network_gateway_id = azurerm_virtual_network_gateway.vpn.id
  local_network_gateway_id   = azurerm_local_network_gateway.dc.id
  shared_key                 = var.tunnel_key
}

resource "azurerm_network_security_group" "web" {
  name                = "nsg-web"
  resource_group_name = azurerm_resource_group.net.name
  location            = azurerm_resource_group.net.location
}

resource "azurerm_network_security_rule" "web_https" {
  name                        = "https-from-private"
  resource_group_name         = azurerm_resource_group.net.name
  network_security_group_name = azurerm_network_security_group.web.name
  priority                    = 100
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "443"
  source_address_prefix       = "10.0.0.0/8"
  destination_address_prefix  = "10.30.1.0/24"
}

resource "azurerm_network_security_rule" "web_deny" {
  name                        = "deny-other-inbound"
  resource_group_name         = azurerm_resource_group.net.name
  network_security_group_name = azurerm_network_security_group.web.name
  priority                    = 4000
  direction                   = "Inbound"
  access                      = "Deny"
  protocol                    = "*"
  source_port_range           = "*"
  destination_port_range      = "*"
  source_address_prefix       = "*"
  destination_address_prefix  = "*"
}

resource "azurerm_subnet_network_security_group_association" "web" {
  subnet_id                 = azurerm_subnet.web.id
  network_security_group_id = azurerm_network_security_group.web.id
}

resource "azurerm_local_network_gateway" "dc" {
  name                = "lng-dc"
  resource_group_name = azurerm_resource_group.net.name
  location            = azurerm_resource_group.net.location
  gateway_address     = "192.0.2.10"
  address_space       = ["10.10.0.0/16"]
}

resource "azurerm_local_network_gateway" "aws" {
  name                = "lng-aws"
  resource_group_name = azurerm_resource_group.net.name
  location            = azurerm_resource_group.net.location
  gateway_address     = var.aws_tunnel_address
  address_space       = ["10.20.0.0/16"]
}

resource "azurerm_virtual_network_gateway_connection" "aws" {
  name                       = "cn-aws"
  resource_group_name        = azurerm_resource_group.net.name
  location                   = azurerm_resource_group.net.location
  type                       = "IPsec"
  virtual_network_gateway_id = azurerm_virtual_network_gateway.vpn.id
  local_network_gateway_id   = azurerm_local_network_gateway.aws.id
  shared_key                 = var.tunnel_key
}
