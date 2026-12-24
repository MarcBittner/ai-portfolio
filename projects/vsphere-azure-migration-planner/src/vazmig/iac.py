"""Terraform for the landing network, private endpoints, gateway and backup vault."""

from __future__ import annotations

import ipaddress

from .model import VM
from .network import CLOUD, subnet_for


def nsg_rules(vms: list[VM], targets: dict[str, str], subnets: list[dict], vlans: dict[str, str]) -> dict[str, list[dict]]:
    cidr = {s["key"]: s["cidr"] for s in subnets}
    by_name = {v.name: v for v in vms}

    def address(vm: VM) -> str:
        if targets[vm.name] in CLOUD:
            return cidr[subnet_for(vm, targets[vm.name])]
        return vlans.get(vm.vlan, "VirtualNetwork")

    found: dict[str, dict[tuple[int, str], set[str]]] = {"app": {}, "data": {}, "private": {}}
    for v in vms:
        for dest, port in v.flows:
            d = by_name[dest]
            if targets[dest] not in CLOUD or targets[v.name] == "retire":
                continue
            key = subnet_for(d, targets[dest])
            found[key].setdefault((port, address(v)), set()).add(f"{v.name} to {dest}")
    if "users" in vlans:
        for v in vms:
            if targets[v.name] == "azure-vm" and v.role == "web":
                found[subnet_for(v, "azure-vm")].setdefault((443, vlans["users"]), set()).add(f"users to {v.name}")
    return {key: [{"port": port, "source": source, "why": ", ".join(sorted(why))}
                  for (port, source), why in sorted(rules.items())] for key, rules in found.items()}


def terraform(vnet: ipaddress.IPv4Network, subnets: list[dict], rules: dict[str, list[dict]], vlans: dict[str, str],
              link_kind: str, has_files: bool, location: str = "westus2") -> str:
    out = [f'''terraform {{
  required_providers {{
    azurerm = {{
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }}
  }}
}}

provider "azurerm" {{
  features {{}}
}}

variable "location" {{
  type    = string
  default = "{location}"
}}

variable "suffix" {{
  type        = string
  description = "Short unique text for names that must be unique in Azure"
}}

resource "azurerm_resource_group" "land" {{
  name     = "rg-landing"
  location = var.location
}}

resource "azurerm_virtual_network" "hub" {{
  name                = "vnet-landing"
  location            = azurerm_resource_group.land.location
  resource_group_name = azurerm_resource_group.land.name
  address_space       = ["{vnet}"]
}}
''']
    for s in subnets:
        pad = 33 if s["key"] == "private" else 20
        fields = [("name", f'"{s["name"]}"'), ("resource_group_name", "azurerm_resource_group.land.name"),
                  ("virtual_network_name", "azurerm_virtual_network.hub.name"), ("address_prefixes", f'["{s["cidr"]}"]')]
        if s["key"] == "private":
            fields.append(("private_endpoint_network_policies", '"Enabled"'))
        body = "\n".join(f"  {k.ljust(pad)} = {v}" for k, v in fields)
        out.append(f'''resource "azurerm_subnet" "{s["key"]}" {{
{body}
}}
''')
    for key, list_ in rules.items():
        body = []
        for i, r in enumerate(list_):
            body.append(f'''  # {r["why"]}
  security_rule {{
    name                       = "allow-{r["port"]}-{i + 1}"
    priority                   = {100 + i * 10}
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_port_range          = "*"
    destination_port_range     = "{r["port"]}"
    source_address_prefix      = "{r["source"]}"
    destination_address_prefix = "*"
  }}''')
        body.append('''  security_rule {
    name                       = "deny-other-inbound"
    priority                   = 4096
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_port_range          = "*"
    destination_port_range     = "*"
    source_address_prefix      = "*"
    destination_address_prefix = "*"
  }''')
        joined = "\n".join(body)
        out.append(f'''resource "azurerm_network_security_group" "{key}" {{
  name                = "nsg-{key}"
  location            = azurerm_resource_group.land.location
  resource_group_name = azurerm_resource_group.land.name

{joined}
}}

resource "azurerm_subnet_network_security_group_association" "{key}" {{
  subnet_id                 = azurerm_subnet.{key}.id
  network_security_group_id = azurerm_network_security_group.{key}.id
}}
''')
    prefixes = ", ".join(f'"{c}"' for c in vlans.values())
    gw_type = "ExpressRoute" if link_kind == "ExpressRoute" else "Vpn"
    sku = "ErGw1AZ" if gw_type == "ExpressRoute" else "VpnGw1AZ"
    vpn_only = "" if gw_type == "ExpressRoute" else '\n  vpn_type            = "RouteBased"'
    out.append(f'''variable "onprem_prefixes" {{
  type    = list(string)
  default = [{prefixes}]
}}

resource "azurerm_public_ip" "gateway" {{
  name                = "pip-gateway"
  location            = azurerm_resource_group.land.location
  resource_group_name = azurerm_resource_group.land.name
  allocation_method   = "Static"
  sku                 = "Standard"
  zones               = ["1", "2", "3"]
}}

resource "azurerm_virtual_network_gateway" "onprem" {{
  name                = "vgw-onprem"
  location            = azurerm_resource_group.land.location
  resource_group_name = azurerm_resource_group.land.name
  type                = "{gw_type}"{vpn_only}
  sku                 = "{sku}"

  ip_configuration {{
    subnet_id            = azurerm_subnet.gateway.id
    public_ip_address_id = azurerm_public_ip.gateway.id
  }}
}}

resource "azurerm_recovery_services_vault" "backup" {{
  name                = "rsv-landing-${{var.suffix}}"
  location            = azurerm_resource_group.land.location
  resource_group_name = azurerm_resource_group.land.name
  sku                 = "Standard"
}}

resource "azurerm_backup_policy_vm" "daily" {{
  name                = "daily-30"
  resource_group_name = azurerm_resource_group.land.name
  recovery_vault_name = azurerm_recovery_services_vault.backup.name

  backup {{
    frequency = "Daily"
    time      = "23:00"
  }}

  retention_daily {{
    count = 30
  }}
}}
''')
    if has_files:
        out.append('''resource "azurerm_storage_account" "files" {
  name                          = "stfiles${var.suffix}"
  resource_group_name           = azurerm_resource_group.land.name
  location                      = azurerm_resource_group.land.location
  account_tier                  = "Standard"
  account_replication_type      = "ZRS"
  public_network_access_enabled = false
  min_tls_version               = "TLS1_2"
}

resource "azurerm_private_dns_zone" "files" {
  name                = "privatelink.file.core.windows.net"
  resource_group_name = azurerm_resource_group.land.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "files" {
  name                  = "link-landing"
  resource_group_name   = azurerm_resource_group.land.name
  private_dns_zone_name = azurerm_private_dns_zone.files.name
  virtual_network_id    = azurerm_virtual_network.hub.id
}

resource "azurerm_private_endpoint" "files" {
  name                = "pe-files"
  location            = azurerm_resource_group.land.location
  resource_group_name = azurerm_resource_group.land.name
  subnet_id           = azurerm_subnet.private.id

  private_service_connection {
    name                           = "files"
    private_connection_resource_id = azurerm_storage_account.files.id
    subresource_names              = ["file"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "files"
    private_dns_zone_ids = [azurerm_private_dns_zone.files.id]
  }
}
''')
    return "\n".join(out)
