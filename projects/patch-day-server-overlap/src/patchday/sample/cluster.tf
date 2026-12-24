resource "azurerm_kubernetes_cluster" "game" {
  name                    = "aks-game-eastus2"
  location                = "eastus2"
  resource_group_name     = "rg-game-live"
  dns_prefix              = "game"
  node_os_upgrade_channel = "NodeImage"

  default_node_pool {
    name       = "system"
    vm_size    = "Standard_D4s_v5"
    node_count = 3
  }

  maintenance_window_node_os {
    frequency   = "Weekly"
    interval    = 1
    day_of_week = "Wednesday"
    start_time  = "02:00"
    utc_offset  = "+00:00"
    duration    = 4
  }

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_kubernetes_cluster_node_pool" "match" {
  name                  = "match"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.game.id
  vm_size               = "Standard_F16s_v2"
  auto_scaling_enabled  = true
  min_count             = 10
  max_count             = 48
  max_pods              = 60

  upgrade_settings {
    max_surge                = "10%"
    drain_timeout_in_minutes = 30
  }
}
