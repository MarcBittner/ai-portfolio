terraform {
  required_providers {
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 3.0"
    }
  }
}

variable "group_ids" {
  description = "Entra ID group object ids, keyed by the group names used in the policies."
  type        = map(string)
}
