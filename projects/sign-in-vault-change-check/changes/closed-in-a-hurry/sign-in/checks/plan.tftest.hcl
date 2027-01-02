# Plans this folder without an Azure account: the provider is a stand-in and every id is made up.
mock_provider "azurerm" {
  override_during = plan
}

override_resource {
  target          = azurerm_virtual_network.signin
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Network/virtualNetworks/vnet-signin-prod"
  }
}

override_resource {
  target          = azurerm_subnet.web
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Network/virtualNetworks/vnet-signin-prod/subnets/snet-web"
  }
}

override_resource {
  target          = azurerm_subnet.endpoints
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Network/virtualNetworks/vnet-signin-prod/subnets/snet-endpoints"
  }
}

override_resource {
  target          = azurerm_virtual_network_peering.to_hub
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Network/virtualNetworks/vnet-signin-prod/virtualNetworkPeerings/peer-signin-to-hub"
  }
}

override_resource {
  target          = azurerm_service_plan.signin
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Web/serverFarms/asp-signin-prod"
  }
}

override_resource {
  target          = azurerm_linux_web_app.signin
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Web/sites/app-signin-prod"
    identity = {
      principal_id = "a0000000-0000-0000-0000-000000000001"
      tenant_id    = "99999999-8888-7777-6666-555555555555"
    }
  }
}

override_resource {
  target          = azurerm_key_vault.signin
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod"
  }
}

override_resource {
  target          = azurerm_private_endpoint.vault
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.Network/privateEndpoints/pe-kv-signin-prod"
  }
}

override_resource {
  target          = azurerm_role_assignment.web_sign
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod/providers/Microsoft.Authorization/roleAssignments/b0000001-0000-0000-0000-000000000000"
  }
}

override_resource {
  target          = azurerm_role_assignment.web_secrets
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod/providers/Microsoft.Authorization/roleAssignments/b0000002-0000-0000-0000-000000000000"
  }
}

override_resource {
  target          = azurerm_role_assignment.admin_portal_secrets
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod/providers/Microsoft.Authorization/roleAssignments/b0000003-0000-0000-0000-000000000000"
  }
}

override_resource {
  target          = azurerm_role_assignment.cert_renewal
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod/providers/Microsoft.Authorization/roleAssignments/b0000004-0000-0000-0000-000000000000"
  }
}

override_resource {
  target          = azurerm_role_assignment.report_job_secrets
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod/providers/Microsoft.Authorization/roleAssignments/b0000005-0000-0000-0000-000000000000"
  }
}

override_resource {
  target          = azurerm_role_assignment.pipeline_secrets
  override_during = plan
  values = {
    id = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-signin-prod/providers/Microsoft.KeyVault/vaults/kv-signin-prod/providers/Microsoft.Authorization/roleAssignments/b0000006-0000-0000-0000-000000000000"
  }
}

run "plan" {
  command = plan
}
