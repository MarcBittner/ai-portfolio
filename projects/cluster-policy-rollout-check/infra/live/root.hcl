# Settings every unit shares. The workspace address is read from the unit's folder name.
locals {
  workspace = basename(dirname(get_original_terragrunt_dir()))
}

terraform {
  source = "${get_parent_terragrunt_dir()}/..//modules/cluster-policies"
}

generate "provider" {
  path      = "provider.tf"
  if_exists = "overwrite_terragrunt"
  contents  = <<-EOT
    provider "databricks" {
      host = "https://${local.workspace}.example.invalid"
    }
  EOT
}

remote_state {
  backend = "local"
  generate = {
    path      = "backend.tf"
    if_exists = "overwrite_terragrunt"
  }
  config = {
    path = "${get_env("STATE_DIR", "/var/lib/terragrunt-state")}/${path_relative_to_include()}/terraform.tfstate"
  }
}
