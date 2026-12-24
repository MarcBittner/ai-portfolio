include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v1//rds"
}

dependency "network" {
  config_path = "../network"

  mock_outputs                            = { vpc_id = "vpc-mock", private_subnet_ids = ["subnet-mock1", "subnet-mock2"] }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

dependency "keys" {
  config_path = "../keys"

  mock_outputs                            = { secondary_key_arn = "arn:aws:kms:us-east-1:000000000000:key/mock-database" }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

inputs = {
  name                = "exchange-documents"
  subnet_ids          = dependency.network.outputs.private_subnet_ids
  storage_encrypted   = true
  kms_key_arn         = dependency.keys.outputs.secondary_key_arn
  deletion_protection = true
}
