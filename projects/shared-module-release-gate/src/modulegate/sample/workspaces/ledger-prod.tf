module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "~> 3.1"

  name              = "ledger-prod"
  vpc_id            = "vpc-04ee6e1032f9af226"
  subnet_ids        = ["subnet-055a687504ad0fce5", "subnet-0b69e76bc4dc86e57"]
  instance_class    = "db.m7g.xlarge"
  allocated_storage = 900
}

output "database_endpoint" {
  value = module.db.endpoint
}
