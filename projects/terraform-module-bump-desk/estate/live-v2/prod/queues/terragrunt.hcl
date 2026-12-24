include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v2//queues"
}

dependency "keys" {
  config_path = "../keys"

  mock_outputs                            = { key_arns = { database = "arn:aws:kms:us-east-1:000000000000:key/mock-database", queues = "arn:aws:kms:us-east-1:000000000000:key/mock-queues" } }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

inputs = {
  prefix      = "exchange"
  queues      = ["inbound", "outbound"]
  kms_key_arn = dependency.keys.outputs.key_arns["queues"]
}
