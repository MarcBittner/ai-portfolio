# The vault holds the key that signs every customer's login.
resource "azurerm_key_vault" "signin" {
  name                       = "kv-signin-prod"
  resource_group_name        = "rg-signin-prod"
  location                   = var.location
  tenant_id                  = var.tenant_id
  sku_name                   = "premium"
  rbac_authorization_enabled = true
  purge_protection_enabled   = true
  soft_delete_retention_days = 90

  public_network_access_enabled = var.vault_public_access

  network_acls {
    default_action = var.vault_public_access ? "Allow" : "Deny"
    bypass         = "None"
  }
}

resource "azurerm_private_endpoint" "vault" {
  name                = "pe-kv-signin-prod"
  resource_group_name = "rg-signin-prod"
  location            = var.location
  subnet_id           = azurerm_subnet.endpoints.id

  private_service_connection {
    name                           = "kv-signin-prod"
    private_connection_resource_id = azurerm_key_vault.signin.id
    subresource_names              = ["vault"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [var.vault_dns_zone_id]
  }
}
