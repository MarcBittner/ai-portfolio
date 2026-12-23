resource "azurerm_log_analytics_workspace" "care" {
  name                = "log-care"
  resource_group_name = azurerm_resource_group.care["primary"].name
  location            = local.regions["primary"]
  sku                 = "PerGB2018"
  retention_in_days   = 365
  tags                = local.tags
}

resource "azurerm_monitor_diagnostic_setting" "care_plans_audit" {
  name                       = "care-plans-audit"
  target_resource_id         = azurerm_mssql_database.care_plans.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.care.id

  enabled_log {
    category = "SQLSecurityAuditEvents"
  }
}

resource "azurerm_monitor_action_group" "oncall" {
  name                = "ag-care-oncall"
  resource_group_name = azurerm_resource_group.care["primary"].name
  short_name          = "oncall"

  webhook_receiver {
    name        = "pagerduty"
    service_uri = var.pagerduty_webhook_url
  }
}

resource "azurerm_monitor_metric_alert" "api_errors" {
  for_each            = local.app_regions
  name                = "care-api-5xx-${each.value}"
  resource_group_name = azurerm_resource_group.care[each.key].name
  scopes              = [azurerm_linux_web_app.care_api[each.key].id]
  severity            = 1
  frequency           = "PT1M"
  window_size         = "PT5M"

  criteria {
    metric_namespace = "Microsoft.Web/sites"
    metric_name      = "Http5xx"
    aggregation      = "Total"
    operator         = "GreaterThan"
    threshold        = 10
  }

  action {
    action_group_id = azurerm_monitor_action_group.oncall.id
  }
}
