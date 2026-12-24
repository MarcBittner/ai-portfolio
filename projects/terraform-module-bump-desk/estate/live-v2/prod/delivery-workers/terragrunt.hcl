include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v2//workers"
}

dependency "network" {
  config_path = "../network"

  mock_outputs                            = { vpc_id = "vpc-mock", private_subnet_ids = ["subnet-mock1", "subnet-mock2"] }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

dependency "documents-db" {
  config_path = "../documents-db"

  mock_outputs                            = { endpoint = "mock-database:5432" }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

dependency "queues" {
  config_path = "../queues"

  mock_outputs                            = { queue_urls = { inbound = "https://mock/inbound", outbound = "https://mock/outbound" } }
  mock_outputs_merge_strategy_with_state  = "shallow"
  mock_outputs_allowed_terraform_commands = ["plan", "show"]
}

inputs = {
  name               = "exchange-delivery"
  vpc_id             = dependency.network.outputs.vpc_id
  subnet_ids         = dependency.network.outputs.private_subnet_ids
  database_endpoint  = dependency.documents-db.outputs.endpoint
  inbound_queue_url  = dependency.queues.outputs.queue_urls["inbound"]
  outbound_queue_url = dependency.queues.outputs.queue_urls["outbound"]
}
