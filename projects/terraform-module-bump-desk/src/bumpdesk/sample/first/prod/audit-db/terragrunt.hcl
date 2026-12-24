include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v2//rds"
}

dependency "network" {
  config_path = "../network"

  mock_outputs                            = { vpc_id = "vpc-mock", private_subnet_ids = ["subnet-mock1", "subnet-mock2"] }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

inputs = {
  name       = "exchange-audit"
  subnet_ids = dependency.network.outputs.private_subnet_ids
}
