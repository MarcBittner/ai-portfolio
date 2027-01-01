# The invented target network of the sample. tests/plan.tftest.hcl plans it against a mocked
# provider, so nothing here needs an Azure subscription.
terraform {
  required_version = ">= 1.9"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.50"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id = "00000000-0000-0000-0000-000000000000"
}

variable "zones" {
  description = "Zones of the outgoing address. Left empty by whoever wrote the import."
  type        = list(string)
  default     = null
}

locals {
  location = "westeurope"
  group    = "rg-claims-prod"
  server   = "10.60.1.4"
}

resource "azurerm_public_ip" "egress" {
  name                = "pip-claims-egress"
  location            = local.location
  resource_group_name = local.group
  allocation_method   = "Static"
  sku                 = "Standard"
  zones               = var.zones
}

resource "azurerm_network_security_group" "app" {
  name                = "nsg-claims-app"
  location            = local.location
  resource_group_name = local.group
}

locals {
  rules = {
    allow-users-https    = { direction = "Inbound", priority = 200, access = "Allow", ports = ["443"], from = "10.20.0.0/16", to = local.server }
    allow-broker-portal  = { direction = "Inbound", priority = 210, access = "Allow", ports = ["8443"], from = "10.20.4.60", to = local.server }
    deny-other-in        = { direction = "Inbound", priority = 4000, access = "Deny", ports = ["*"], from = "*", to = "*" }
    allow-sql            = { direction = "Outbound", priority = 200, access = "Allow", ports = ["1433"], from = local.server, to = "10.20.4.21" }
    allow-domain         = { direction = "Outbound", priority = 210, access = "Allow", ports = ["53", "88", "389", "445"], from = local.server, to = "10.20.4.5" }
    allow-mail           = { direction = "Outbound", priority = 220, access = "Allow", ports = ["25"], from = local.server, to = "10.20.4.25" }
    allow-internal-web   = { direction = "Outbound", priority = 230, access = "Allow", ports = ["443", "8000-8100"], from = local.server, to = "10.20.4.0/24" }
    allow-partners-https = { direction = "Outbound", priority = 240, access = "Allow", ports = ["443"], from = local.server, to = "Internet" }
    deny-other-out       = { direction = "Outbound", priority = 4000, access = "Deny", ports = ["*"], from = "*", to = "*" }
  }
}

resource "azurerm_network_security_rule" "app" {
  for_each                    = local.rules
  name                        = each.key
  resource_group_name         = local.group
  network_security_group_name = azurerm_network_security_group.app.name
  direction                   = each.value.direction
  priority                    = each.value.priority
  access                      = each.value.access
  protocol                    = each.value.ports == ["*"] ? "*" : "Tcp"
  source_port_range           = "*"
  destination_port_range      = length(each.value.ports) == 1 ? each.value.ports[0] : null
  destination_port_ranges     = length(each.value.ports) > 1 ? each.value.ports : null
  source_address_prefix       = each.value.from
  destination_address_prefix  = each.value.to
}
