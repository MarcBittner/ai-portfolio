resource "azurerm_cdn_frontdoor_profile" "care" {
  name                = "afd-care"
  resource_group_name = azurerm_resource_group.care["primary"].name
  sku_name            = "Premium_AzureFrontDoor"
  tags                = local.tags
}

resource "azurerm_cdn_frontdoor_origin_group" "care_api" {
  name                     = "care-api"
  cdn_frontdoor_profile_id = azurerm_cdn_frontdoor_profile.care.id

  load_balancing {}

  health_probe {
    path                = "/health"
    protocol            = "Https"
    interval_in_seconds = 30
  }
}

resource "azurerm_cdn_frontdoor_origin" "care_api" {
  for_each                       = local.app_regions
  name                           = "care-api-${each.value}"
  cdn_frontdoor_origin_group_id  = azurerm_cdn_frontdoor_origin_group.care_api.id
  host_name                      = azurerm_linux_web_app.care_api[each.key].default_hostname
  origin_host_header             = azurerm_linux_web_app.care_api[each.key].default_hostname
  certificate_name_check_enabled = true
  priority                       = each.key == "primary" ? 1 : 2
}

resource "azurerm_cdn_frontdoor_firewall_policy" "care" {
  name                = "wafcare"
  resource_group_name = azurerm_resource_group.care["primary"].name
  sku_name            = azurerm_cdn_frontdoor_profile.care.sku_name
  mode                = "Prevention"

  managed_rule {
    type    = "Microsoft_DefaultRuleSet"
    version = "2.1"
    action  = "Block"
  }
}
