include "root" {
  path = find_in_parent_folders("root.hcl")
}

locals {
  shared   = jsondecode(file("${get_terragrunt_dir()}/../../../_shared/jobs-policy.json"))
  own_file = "${get_terragrunt_dir()}/jobs-policy.override.json"
  own      = jsondecode(fileexists(local.own_file) ? file(local.own_file) : "{}")
}

inputs = {
  policies = {
    "scheduled-jobs" = {
      name       = "Scheduled jobs"
      definition = jsonencode(merge(local.shared, local.own))
      can_use    = ["job-runners"]
    }
  }
}
