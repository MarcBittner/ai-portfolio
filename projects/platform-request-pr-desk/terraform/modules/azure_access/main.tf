terraform {
  required_providers {
    azurerm = { source = "hashicorp/azurerm", version = "~> 4.0" }
  }
}

variable "scope" {
  type = string
}
variable "group_object_id" {
  type = string
}
variable "role_name" {
  type = string
}
variable "tags" {
  type = map(string)
  validation {
    condition     = alltrue([for k in ["owner", "cost_center", "data_class", "change_id"] : contains(keys(var.tags), k)])
    error_message = "tags must include owner, cost_center, data_class and change_id."
  }
}

resource "azurerm_role_assignment" "this" {
  scope                = var.scope
  role_definition_name = var.role_name
  principal_id         = var.group_object_id
  description          = "change ${var.tags["change_id"]}"
}
