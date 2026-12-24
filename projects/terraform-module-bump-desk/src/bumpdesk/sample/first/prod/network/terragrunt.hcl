include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v2//network"
}

inputs = {
  name = "exchange-prod"
  cidr = "10.20.0.0/16"
  zones = {
    "us-east-1a" = { public = "10.20.1.0/24", private = "10.20.11.0/24" }
    "us-east-1b" = { public = "10.20.0.0/24", private = "10.20.10.0/24" }
  }
}
