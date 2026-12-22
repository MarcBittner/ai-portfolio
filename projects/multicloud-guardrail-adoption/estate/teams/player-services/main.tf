resource "azurerm_storage_account" "saves" {
  name                = "playersaves"
  resource_group_name = "players-prod"
}

resource "azurerm_role_assignment" "oncall" {
  principal_id         = "oncall-group"
  role_definition_name = "Owner"
  scope                = "/subscriptions/players-prod"
}
