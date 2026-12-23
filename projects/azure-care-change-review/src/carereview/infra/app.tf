resource "azurerm_service_plan" "care" {
  for_each               = local.app_regions
  name                   = "asp-care-${each.value}"
  resource_group_name    = azurerm_resource_group.care[each.key].name
  location               = each.value
  os_type                = "Linux"
  sku_name               = "P1v3"
  worker_count           = 2
  zone_balancing_enabled = true
  tags                   = local.tags
}

resource "azurerm_linux_web_app" "care_api" {
  for_each            = local.app_regions
  name                = "app-care-api-${each.value}"
  resource_group_name = azurerm_resource_group.care[each.key].name
  location            = each.value
  service_plan_id     = azurerm_service_plan.care[each.key].id
  https_only          = true
  tags                = local.tags

  identity {
    type = "SystemAssigned"
  }

  site_config {
    minimum_tls_version               = "1.2"
    health_check_path                 = "/health"
    health_check_eviction_time_in_min = 5
  }
}
