resource "azurerm_storage_account" "saves" {
  name                = "playersaves"
  resource_group_name = "players-prod"
  customer_managed_key {
    key_vault_key_id = azurerm_key_vault_key.saves.id
  }
}

resource "azurerm_role_assignment" "oncall" {
  principal_id         = "oncall-group"
  role_definition_name = "Reader"
  scope                = "/subscriptions/players-prod"
}
