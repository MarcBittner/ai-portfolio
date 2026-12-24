include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v1//network"
}

inputs = {
  name          = "exchange-prod"
  cidr          = "10.20.0.0/16"
  azs           = ["us-east-1b", "us-east-1a"]
  public_cidrs  = ["10.20.0.0/24", "10.20.1.0/24"]
  private_cidrs = ["10.20.10.0/24", "10.20.11.0/24"]
}
