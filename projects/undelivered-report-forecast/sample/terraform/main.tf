# The made-up file exchange: our two AS2 profiles, one per certificate, and one connector per partner.
# Switching a partner to the new certificate is one word in var.profile_by_partner.
terraform {
  required_version = ">= 1.9"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}

provider "aws" {
  region = "us-east-1"
}

variable "profile_by_partner" {
  description = "Which of our certificates each partner's connector signs with: old or new."
  type        = map(string)
  default = {
    alder   = "old"
    birch   = "old"
    cedar   = "old"
    dogwood = "old"
    elm     = "old"
    fir     = "old"
    hazel   = "old"
    juniper = "old"
    linden  = "old"
  }

  validation {
    condition     = alltrue([for word in values(var.profile_by_partner) : contains(["old", "new"], word)])
    error_message = "Each partner is either \"old\" or \"new\"."
  }
}

# The keys are imported outside Terraform, so that no private key reaches the state file.
variable "our_certificate_ids" {
  type = object({ old = string, new = string })
  default = {
    old = "cert-00000000000000001"
    new = "cert-00000000000000002"
  }
}

variable "partner_certificate_ids" {
  type = map(list(string))
  default = {
    alder   = ["cert-00000000000000003"]
    birch   = ["cert-00000000000000005"]
    cedar   = ["cert-00000000000000006"]
    dogwood = ["cert-00000000000000007", "cert-00000000000000008"]
    elm     = ["cert-00000000000000009"]
    fir     = ["cert-0000000000000000a"]
    hazel   = ["cert-0000000000000000c"]
    juniper = ["cert-0000000000000000d"]
    linden  = ["cert-0000000000000000e"]
  }
}

variable "access_role" {
  type    = string
  default = "arn:aws:iam::000000000000:role/example-report-transfer"
}

resource "aws_transfer_profile" "ours" {
  for_each        = var.our_certificate_ids
  as2_id          = "EXAMPLE-PHARMACY-GROUP"
  profile_type    = "LOCAL"
  certificate_ids = [each.value]
}

resource "aws_transfer_profile" "partner" {
  for_each        = var.partner_certificate_ids
  as2_id          = upper(each.key)
  profile_type    = "PARTNER"
  certificate_ids = each.value
}

resource "aws_transfer_connector" "partner" {
  for_each    = var.partner_certificate_ids
  access_role = var.access_role
  url         = "https://as2.${each.key}.example/inbox"

  as2_config {
    local_profile_id      = aws_transfer_profile.ours[var.profile_by_partner[each.key]].profile_id
    partner_profile_id    = aws_transfer_profile.partner[each.key].profile_id
    signing_algorithm     = "SHA256"
    encryption_algorithm  = "AES256_CBC"
    compression           = "DISABLED"
    mdn_response          = "SYNC"
    mdn_signing_algorithm = "DEFAULT"
  }

  tags = {
    partner = each.key
  }
}
