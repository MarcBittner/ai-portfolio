resource "azurerm_kubernetes_cluster_node_pool" "database" {
  name                  = substr(replace(var.name, "-", ""), 0, 12)
  kubernetes_cluster_id = var.kubernetes_cluster_id
  vm_size               = var.machine_type
  node_count            = var.node_count
  node_labels           = { database = var.name }
  node_taints           = ["database=${var.name}:NoSchedule"]
}

resource "azurerm_network_security_rule" "database" {
  name                        = "${var.name}-db"
  priority                    = 200
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "3306"
  source_address_prefixes     = var.allowed_cidrs
  destination_address_prefix  = "VirtualNetwork"
  resource_group_name         = var.resource_group_name
  network_security_group_name = var.network_security_group_name
}

resource "azurerm_storage_account" "backups" {
  name                            = substr(replace("${var.name}backups", "-", ""), 0, 24)
  location                        = var.region
  resource_group_name             = var.resource_group_name
  account_tier                    = "Standard"
  account_replication_type        = "GRS"
  allow_nested_items_to_be_public = false

  blob_properties {
    delete_retention_policy {
      days = var.backup_retention_days
    }
  }
}

resource "azurerm_storage_management_policy" "backups" {
  storage_account_id = azurerm_storage_account.backups.id

  rule {
    name    = "retention"
    enabled = true
    filters {
      blob_types = ["blockBlob"]
    }
    actions {
      base_blob {
        delete_after_days_since_modification_greater_than = var.backup_retention_days
      }
    }
  }
}
