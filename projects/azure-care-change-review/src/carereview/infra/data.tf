resource "azurerm_mssql_server" "care" {
  for_each                      = local.regions
  name                          = "sql-care-${each.value}"
  resource_group_name           = azurerm_resource_group.care[each.key].name
  location                      = each.value
  version                       = "12.0"
  minimum_tls_version           = "1.2"
  public_network_access_enabled = false
  tags                          = local.tags

  azuread_administrator {
    login_username              = "sql-care-admins"
    object_id                   = var.sql_admin_group_object_id
    azuread_authentication_only = true
  }
}

resource "azurerm_mssql_database" "care_plans" {
  name           = "care-plans"
  server_id      = azurerm_mssql_server.care["primary"].id
  sku_name       = "BC_Gen5_2"
  zone_redundant = true
  tags           = local.tags
}

resource "azurerm_mssql_failover_group" "care" {
  name      = "fog-care"
  server_id = azurerm_mssql_server.care["primary"].id
  databases = [azurerm_mssql_database.care_plans.id]

  partner_server {
    id = azurerm_mssql_server.care["secondary"].id
  }

  read_write_endpoint_failover_policy {
    mode          = "Automatic"
    grace_minutes = 60
  }
}

resource "azurerm_storage_account" "records" {
  name                            = "stcarerecords"
  resource_group_name             = azurerm_resource_group.care["primary"].name
  location                        = local.regions["primary"]
  account_tier                    = "Standard"
  account_replication_type        = "GZRS"
  min_tls_version                 = "TLS1_2"
  public_network_access_enabled   = false
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  tags                            = local.tags
}
