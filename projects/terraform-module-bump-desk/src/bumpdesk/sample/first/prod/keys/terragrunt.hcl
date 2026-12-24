include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "${get_repo_root()}/catalog/v2//keys"
}

inputs = {
  names = ["database", "queues"]
}
