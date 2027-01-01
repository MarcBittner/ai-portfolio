terraform {
  required_providers {
    databricks = {
      source  = "databricks/databricks"
      version = "1.90.0"
    }
  }
}

variable "policies" {
  description = "One entry per cluster policy. The key is part of the Terraform address."
  type = map(object({
    name       = string
    definition = string
    can_use    = list(string)
  }))
}

resource "databricks_cluster_policy" "this" {
  for_each   = var.policies
  name       = each.value.name
  definition = each.value.definition
}

resource "databricks_permissions" "use" {
  for_each          = var.policies
  cluster_policy_id = databricks_cluster_policy.this[each.key].id

  dynamic "access_control" {
    for_each = each.value.can_use
    content {
      group_name       = access_control.value
      permission_level = "CAN_USE"
    }
  }
}
