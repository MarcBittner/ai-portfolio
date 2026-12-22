terraform {
  required_providers {
    spacelift = { source = "spacelift-io/spacelift" }
  }
}

variable "repository" {
  type = string
}

variable "clusters" {
  type = map(object({ env = string, region = string }))
}

locals {
  dev     = { for n, c in var.clusters : n => c if c.env == "dev" }
  staging = { for n, c in var.clusters : n => c if c.env == "staging" }
  prod    = { for n, c in var.clusters : n => c if c.env == "prod" }
}

resource "spacelift_stack" "telemetry" {
  for_each     = var.clusters
  name         = "telemetry-${each.key}"
  repository   = var.repository
  branch       = "main"
  project_root = "telemetry/${each.key}"
  labels       = ["env:${each.value.env}", "region:${each.value.region}"]
  autodeploy   = each.value.env != "prod"
}

# A region's staging stack waits for its dev stack, and its prod stacks wait for staging.
resource "spacelift_stack_dependency" "staging" {
  for_each            = local.staging
  stack_id            = spacelift_stack.telemetry[each.key].id
  depends_on_stack_id = one([for n, c in local.dev : spacelift_stack.telemetry[n].id if c.region == each.value.region])
}

resource "spacelift_stack_dependency" "prod" {
  for_each            = local.prod
  stack_id            = spacelift_stack.telemetry[each.key].id
  depends_on_stack_id = one([for n, c in local.staging : spacelift_stack.telemetry[n].id if c.region == each.value.region])
}
