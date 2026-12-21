# Account factory entry. An account created under an OU inherits that OU's SCPs and the
# organization CloudTrail, so guardrails do not drift as services and environments are added.

variable "name" {
  type = string
}

variable "email" {
  type = string
}

variable "parent_ou_id" {
  type = string
}

variable "service" {
  type = string
}

resource "aws_organizations_account" "this" {
  name      = var.name
  email     = var.email
  parent_id = var.parent_ou_id
  tags = {
    Service   = var.service
    ManagedBy = "terraform"
    Owner     = "platform"
  }
  lifecycle {
    ignore_changes = [email]
  }
}

output "account_id" {
  value = aws_organizations_account.this.id
}
