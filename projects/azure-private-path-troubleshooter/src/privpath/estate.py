"""An invented hybrid estate: one datacenter, a hub VNet, a production data spoke and a development spoke."""

SUBNETS = {
    "onprem": {"label": "Datacenter LAN", "vnet": "onprem", "cidr": "10.10.0.0/16", "nsg": None},
    "snet-ir": {"label": "Data Factory self-hosted runtime", "vnet": "vnet-data-prod", "cidr": "10.20.1.0/24", "nsg": "nsg-ir"},
    "snet-dbx": {"label": "Databricks cluster subnet", "vnet": "vnet-data-prod", "cidr": "10.20.2.0/24", "nsg": "nsg-dbx"},
    "snet-pe": {"label": "Private Endpoint subnet", "vnet": "vnet-data-prod", "cidr": "10.20.9.0/24", "nsg": "nsg-pe"},
    "snet-an": {"label": "Analytics endpoint subnet", "vnet": "vnet-analytics", "cidr": "10.40.9.0/24", "nsg": "nsg-an"},
    "snet-dev": {"label": "Developer VMs", "vnet": "vnet-app-dev", "cidr": "10.30.1.0/24", "nsg": None},
    "internet": {"label": "Public internet", "vnet": "internet", "cidr": "0.0.0.0/0", "nsg": None},
}

# name, private endpoint IP, public IP (documentation range), private DNS zone, port
SERVICES = {
    "kv-mission-prod": {"label": "Key Vault", "private_ip": "10.20.9.4", "public_ip": "203.0.113.10",
                        "zone": "privatelink.vaultcore.azure.net", "port": 443},
    "stmissionlake": {"label": "Data Lake Storage Gen2", "private_ip": "10.20.9.5", "public_ip": "203.0.113.20",
                      "zone": "privatelink.dfs.core.windows.net", "port": 443},
    "syn-mission-prod": {"label": "Synapse SQL", "private_ip": "10.40.9.6", "public_ip": "203.0.113.30",
                         "zone": "privatelink.sql.azuresynapse.net", "port": 1433},
    "sql-onprem": {"label": "On-premises SQL Server", "private_ip": "10.10.5.20", "public_ip": None,
                   "zone": None, "port": 1433},
}


def rule(name, priority, direction, access, source, destination, port):
    return {"name": name, "priority": priority, "direction": direction, "access": access,
            "source": source, "destination": destination, "port": port}


def baseline():
    return {
        "zone_links": {
            "privatelink.vaultcore.azure.net": ["vnet-hub"],
            "privatelink.dfs.core.windows.net": ["vnet-hub", "vnet-data-prod"],
            "privatelink.sql.azuresynapse.net": ["vnet-hub", "vnet-analytics"],
        },
        "onprem_forwards": ["privatelink.vaultcore.azure.net", "privatelink.sql.azuresynapse.net",
                            "privatelink.dfs.core.windows.net"],
        "peerings": {"vnet-data-prod": {"use_remote_gateways": True}, "vnet-analytics": {"use_remote_gateways": False}, "vnet-app-dev": {"use_remote_gateways": False}},
        "public_access": {"kv-mission-prod": False, "stmissionlake": False, "syn-mission-prod": False},
        "nsgs": {
            "nsg-ir": [rule("deny-rfc1918-egress", 200, "Outbound", "Deny", "*", "10.10.0.0/16", "*")],
            "nsg-dbx": [],
            "nsg-pe": [
                rule("allow-ir-https", 100, "Inbound", "Allow", "10.20.1.0/24", "10.20.9.0/24", 443),
                rule("deny-all-inbound", 4000, "Inbound", "Deny", "*", "*", "*"),
            ],
            "nsg-an": [
                rule("allow-onprem-sql", 100, "Inbound", "Allow", "10.10.0.0/16", "10.40.9.6/32", 1433),
                rule("deny-all-inbound", 4000, "Inbound", "Deny", "*", "*", "*"),
            ],
        },
    }
