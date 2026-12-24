# The deploy script sets the ledger from these values. The test network uses this module too.
variable "redeem_cap" { type = number }

variable "admin_waits_hours" {
  type    = number
  default = 48
}

locals {
  limits = {
    "redeem/cap"        = var.redeem_cap
    "admin/waits_hours" = var.admin_waits_hours
  }
}

resource "aws_ssm_parameter" "limit" {
  for_each = local.limits
  name     = "/issuer/ledger/${each.key}"
  type     = "String"
  value    = tostring(each.value)
}
