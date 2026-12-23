# Warehouse roles and grants, read from the same file the app enforces.
terraform {
  required_version = ">= 1.5"
  required_providers {
    snowflake = {
      source  = "snowflakedb/snowflake"
      version = "~> 2.0"
    }
  }
}

variable "database" {
  type    = string
  default = "GTM"
}

variable "schema" {
  type    = string
  default = "FOUNDATION"
}

locals {
  policy = jsondecode(file("${path.module}/../src/gtmfoundation/access.json"))
  grants = { for pair in flatten([
    for role, rules in local.policy.roles : [for t in rules.tables : { role = role, table = t }]
  ]) : "${pair.role}.${pair.table}" => pair }
}

resource "snowflake_account_role" "gtm" {
  for_each = local.policy.roles
  name     = upper("GTM_${each.key}")
}

resource "snowflake_grant_privileges_to_account_role" "read" {
  for_each          = local.grants
  account_role_name = snowflake_account_role.gtm[each.value.role].name
  privileges        = ["SELECT"]
  on_schema_object {
    object_type = "TABLE"
    object_name = "\"${var.database}\".\"${var.schema}\".\"${upper(each.value.table)}\""
  }
}
