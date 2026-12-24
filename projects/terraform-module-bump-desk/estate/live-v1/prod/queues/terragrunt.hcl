include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v1//queues"
}

dependency "keys" {
  config_path = "../keys"

  mock_outputs                            = { primary_key_arn = "arn:aws:kms:us-east-1:000000000000:key/mock-queues" }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

inputs = {
  prefix      = "exchange"
  kms_key_arn = dependency.keys.outputs.primary_key_arn
}
