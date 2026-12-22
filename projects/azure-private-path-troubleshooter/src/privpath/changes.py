"""Tickets, the candidate Terraform fixes for each, the guardrail gate and the change request."""
from .engine import trace
from .estate import SERVICES, SUBNETS, baseline, rule

# Connections that must stay blocked whatever a fix does.
MUST_BLOCK = [
    ("internet", "kv-mission-prod", "SC-7", "Internet cannot reach Key Vault"),
    ("internet", "stmissionlake", "SC-7", "Internet cannot reach the data lake"),
    ("snet-dev", "stmissionlake", "AC-4", "Development cannot reach production data"),
    ("snet-dev", "kv-mission-prod", "AC-4", "Development cannot read production secrets"),
]


def _link_vault(cfg):
    cfg["zone_links"]["privatelink.vaultcore.azure.net"].append("vnet-data-prod")


def _open_vault(cfg):
    cfg["public_access"]["kv-mission-prod"] = True


def _allow_sql(cfg):
    cfg["nsgs"]["nsg-ir"].append(rule("allow-onprem-sql-egress", 190, "Outbound", "Allow", "10.20.1.0/24", "10.10.5.20/32", 1433))


def _drop_deny(cfg):
    cfg["nsgs"]["nsg-ir"].clear()


def _allow_dbx(cfg):
    cfg["nsgs"]["nsg-pe"].append(rule("allow-dbx-lake", 120, "Inbound", "Allow", "10.20.2.0/24", "10.20.9.5/32", 443))


def _allow_any_pe(cfg):
    cfg["nsgs"]["nsg-pe"].append(rule("allow-any-https", 90, "Inbound", "Allow", "*", "*", 443))


def _gateway_transit(cfg):
    cfg["peerings"]["vnet-analytics"]["use_remote_gateways"] = True


def _open_synapse(cfg):
    cfg["public_access"]["syn-mission-prod"] = True


def _nsg_rule(name, priority, direction, source, destination, port, nsg):
    return f'''resource "azurerm_network_security_rule" "{name.replace('-', '_')}" {{
  name                        = "{name}"
  priority                    = {priority}
  direction                   = "{direction}"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_address_prefix       = "{source}"
  source_port_range           = "*"
  destination_address_prefix  = "{destination}"
  destination_port_range      = "{port}"
  resource_group_name         = azurerm_resource_group.net.name
  network_security_group_name = azurerm_network_security_group.{nsg}.name
}}
'''


TICKETS = {
    "INC-4182": {
        "title": "Nightly pipeline fails: cannot read secrets from Key Vault",
        "source": "snet-ir", "service": "kv-mission-prod",
        "report": "Data engineering: the runtime gets 403 Forbidden from the vault since it moved into the data spoke.",
        "fixes": {
            "private": {"label": "Link the private DNS zone to the data VNet", "apply": _link_vault, "terraform": '''resource "azurerm_private_dns_zone_virtual_network_link" "vault_data_prod" {
  name                  = "vault-to-data-prod"
  resource_group_name   = azurerm_resource_group.net.name
  private_dns_zone_name = azurerm_private_dns_zone.vault.name
  virtual_network_id    = azurerm_virtual_network.data_prod.id
}
'''},
            "quick": {"label": "Enable public access on the vault", "apply": _open_vault, "terraform": '''# in azurerm_key_vault.mission
public_network_access_enabled = true
'''},
        },
    },
    "INC-4190": {
        "title": "Data Factory copy activity times out against on-premises SQL",
        "source": "snet-ir", "service": "sql-onprem",
        "report": "The linked service test hangs on port 1433. The database team sees no inbound connection.",
        "fixes": {
            "private": {"label": "Allow only the runtime subnet to that server on 1433", "apply": _allow_sql,
                        "terraform": _nsg_rule("allow-onprem-sql-egress", 190, "Outbound", "10.20.1.0/24", "10.10.5.20/32", 1433, "ir")},
            "quick": {"label": "Delete the deny rule", "apply": _drop_deny, "terraform": '''# remove the security_rule "deny-rfc1918-egress" from azurerm_network_security_group.ir
'''},
        },
    },
    "INC-4203": {
        "title": "Databricks job cannot reach the data lake",
        "source": "snet-dbx", "service": "stmissionlake",
        "report": "Reads from the lake time out from the new cluster subnet. Other subnets work.",
        "fixes": {
            "private": {"label": "Allow the cluster subnet to the lake endpoint on 443", "apply": _allow_dbx,
                        "terraform": _nsg_rule("allow-dbx-lake", 120, "Inbound", "10.20.2.0/24", "10.20.9.5/32", 443, "pe")},
            "quick": {"label": "Allow any source to the endpoint subnet on 443", "apply": _allow_any_pe,
                      "terraform": _nsg_rule("allow-any-https", 90, "Inbound", "*", "*", 443, "pe")},
        },
    },
    "INC-4217": {
        "title": "Analysts in the datacenter cannot open Synapse",
        "source": "onprem", "service": "syn-mission-prod",
        "report": "SQL clients on the datacenter LAN time out. DNS already returns the private address.",
        "fixes": {
            "private": {"label": "Use the hub gateway from the analytics spoke peering", "apply": _gateway_transit, "terraform": '''resource "azurerm_virtual_network_peering" "analytics_to_hub" {
  name                      = "analytics-to-hub"
  resource_group_name       = azurerm_resource_group.net.name
  virtual_network_name      = azurerm_virtual_network.analytics.name
  remote_virtual_network_id = azurerm_virtual_network.hub.id
  allow_forwarded_traffic   = true
  use_remote_gateways       = true
}
'''},
            "quick": {"label": "Enable public access on Synapse", "apply": _open_synapse, "terraform": '''# in azurerm_synapse_workspace.mission
public_network_access_enabled = true
'''},
        },
    },
}


def diagnose(ticket_id):
    t = TICKETS[ticket_id]
    return trace(baseline(), t["source"], t["service"])


def review(ticket_id, fix_id):
    t = TICKETS[ticket_id]
    fix = t["fixes"][fix_id]
    cfg = baseline()
    fix["apply"](cfg)
    after = trace(cfg, t["source"], t["service"])
    checks = [{"control": "Fix", "name": "The reported connection now works", "ok": after["reachable"]}]
    for source, service, control, name in MUST_BLOCK:
        checks.append({"control": control, "name": name, "ok": not trace(cfg, source, service)["reachable"]})
    opened = [s for s, on in cfg["public_access"].items() if on]
    checks.append({"control": "SC-7", "name": "No data service accepts public network access", "ok": not opened})
    broad = [r["name"] for rules in cfg["nsgs"].values() for r in rules if r["access"] == "Allow" and r["source"] == "*"]
    checks.append({"control": "AC-4", "name": "No allow rule takes any source", "ok": not broad})
    still_denied = any(r["name"] == "deny-rfc1918-egress" for r in cfg["nsgs"]["nsg-ir"])
    checks.append({"control": "CM-3", "name": "No existing deny rule is removed", "ok": still_denied})
    return {"ticket": ticket_id, "fix": fix_id, "label": fix["label"], "terraform": fix["terraform"],
            "after": after, "checks": checks, "approved": all(c["ok"] for c in checks)}


def change_request(ticket_id, fix_id):
    r = review(ticket_id, fix_id)
    if not r["approved"]:
        return None
    t = TICKETS[ticket_id]
    before = diagnose(ticket_id)
    blocked = next(h for h in before["hops"] if not h["ok"])
    checks = "\n".join(f"- [x] {c['control']}: {c['name']}" for c in r["checks"])
    return f"""# Change request for {ticket_id}: {t['title']}

## Cause
Blocked at {blocked['hop']}. {blocked['detail']}.

## Change
{r['label']}.

```hcl
{r['terraform']}```

## Checks run on the proposed configuration
{checks}

## Verification after apply
From {SUBNETS[t['source']]['label']}, resolve and connect to {t['service']} on port {SERVICES[t['service']]['port']}.

## Rollback
Revert the merge request and apply the pipeline again.

## Approval
Change board: ____________    Planned window: ____________
"""
