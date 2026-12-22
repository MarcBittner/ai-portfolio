terraform {
  required_providers {
    google = { source = "hashicorp/google", version = "~> 6.0" }
  }
}

variable "project" {
  type = string
}
variable "group_email" {
  type = string
}
variable "role" {
  type = string
}
variable "tags" {
  type = map(string)
  validation {
    condition     = alltrue([for k in ["owner", "cost_center", "data_class", "change_id"] : contains(keys(var.tags), k)])
    error_message = "tags must include owner, cost_center, data_class and change_id."
  }
}

resource "google_project_iam_member" "this" {
  project = var.project
  role    = var.role
  member  = "group:${var.group_email}"
}
