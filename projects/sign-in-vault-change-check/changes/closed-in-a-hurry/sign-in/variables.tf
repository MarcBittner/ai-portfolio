variable "subscription_id" {
  type    = string
  default = "11111111-2222-3333-4444-555555555555"
}

variable "tenant_id" {
  type    = string
  default = "99999999-8888-7777-6666-555555555555"
}

variable "location" {
  type    = string
  default = "westeurope"
}

# Owned by the platform team. The zone is declared in ../platform/main.bicep.
variable "vault_dns_zone_id" {
  type    = string
  default = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-hub-prod/providers/Microsoft.Network/privateDnsZones/privatelink.vaultcore.azure.net"
}

variable "hub_network_id" {
  type    = string
  default = "/subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-hub-prod/providers/Microsoft.Network/virtualNetworks/vnet-hub-prod"
}

# Object ids of the identities of services that other teams run.
variable "admin_portal_principal_id" {
  type    = string
  default = "a0000000-0000-0000-0000-000000000002"
}

variable "cert_renewal_principal_id" {
  type    = string
  default = "a0000000-0000-0000-0000-000000000003"
}

variable "report_job_principal_id" {
  type    = string
  default = "a0000000-0000-0000-0000-000000000004"
}

variable "release_pipeline_principal_id" {
  type    = string
  default = "a0000000-0000-0000-0000-000000000005"
}
