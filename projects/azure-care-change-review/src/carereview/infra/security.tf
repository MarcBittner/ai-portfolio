resource "azurerm_key_vault" "care" {
  for_each                      = local.regions
  name                          = "kv-care-${each.value}"
  resource_group_name           = azurerm_resource_group.care[each.key].name
  location                      = each.value
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = "standard"
  rbac_authorization_enabled    = true
  purge_protection_enabled      = true
  public_network_access_enabled = false
  tags                          = local.tags
}

resource "azurerm_role_assignment" "api_reads_secrets" {
  for_each             = local.app_regions
  scope                = azurerm_key_vault.care[each.key].id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_linux_web_app.care_api[each.key].identity[0].principal_id
}
