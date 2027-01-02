resource "azurerm_role_assignment" "web_sign" {
  scope                = azurerm_key_vault.signin.id
  role_definition_name = "Key Vault Crypto User"
  principal_id         = azurerm_linux_web_app.signin.identity[0].principal_id
}

resource "azurerm_role_assignment" "web_secrets" {
  scope                = azurerm_key_vault.signin.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_linux_web_app.signin.identity[0].principal_id
}

resource "azurerm_role_assignment" "admin_portal_secrets" {
  scope                = azurerm_key_vault.signin.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = var.admin_portal_principal_id
}

resource "azurerm_role_assignment" "cert_renewal" {
  scope                = azurerm_key_vault.signin.id
  role_definition_name = "Key Vault Certificates Officer"
  principal_id         = var.cert_renewal_principal_id
}

resource "azurerm_role_assignment" "report_job_secrets" {
  scope                = azurerm_key_vault.signin.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = var.report_job_principal_id
}

resource "azurerm_role_assignment" "pipeline_secrets" {
  scope                = azurerm_key_vault.signin.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = var.release_pipeline_principal_id
}
