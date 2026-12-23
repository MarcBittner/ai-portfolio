"""Proposed changes to the platform, each as text edits to the Terraform on the main branch."""

from .terraform import base_files

VENDOR_RULE = """resource "azurerm_mssql_firewall_rule" "vendor" {
  name             = "vendor"
  server_id        = azurerm_mssql_server.care["primary"].id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "255.255.255.255"
}

"""

CHANGES = {
    "main": {"title": "Main branch today (no change)", "asks": "The platform as it runs now.", "edits": []},
    "one-region": {
        "title": "Save money: run the care API in one region",
        "asks": "The second region sits mostly idle. Stop paying for its App Service plan.",
        "edits": [("main.tf", "app_regions = local.regions", 'app_regions = {\n    primary = "eastus2"\n  }')],
    },
    "vendor-access": {
        "title": "Let a reporting vendor query the database",
        "asks": "A vendor needs to run monthly reports. Open the SQL server so they can connect.",
        "edits": [
            ("data.tf", "public_network_access_enabled = false\n  tags", "public_network_access_enabled = true\n  tags"),
            (
                "data.tf",
                'resource "azurerm_mssql_database" "care_plans" {',
                VENDOR_RULE + 'resource "azurerm_mssql_database" "care_plans" {',
            ),
        ],
    },
    "cheap-storage": {
        "title": "Cut storage cost for medical records",
        "asks": "Records storage is replicated to another region. Keep one local copy set instead.",
        "edits": [("data.tf", '= "GZRS"', '= "ZRS"')],
    },
    "trim-logs": {
        "title": "Trim the logging bill",
        "asks": "Keep logs for 30 days and stop shipping database audit events.",
        "edits": [
            ("monitor.tf", "retention_in_days   = 365", "retention_in_days   = 30"),
            ("monitor.tf", 'category = "SQLSecurityAuditEvents"', 'category = "Timeouts"'),
        ],
    },
    "enrollment": {
        "title": "Add capacity for open enrollment",
        "asks": "Double the care API workers in both regions before enrollment opens.",
        "edits": [("app.tf", "worker_count           = 2", "worker_count           = 4")],
    },
}


def proposed(change_id: str) -> dict[str, str]:
    files = base_files()
    for name, old, new in CHANGES[change_id]["edits"]:
        if old not in files[name]:
            raise RuntimeError(f"{change_id}: edit no longer applies to {name}")
        files[name] = files[name].replace(old, new)
    return files
