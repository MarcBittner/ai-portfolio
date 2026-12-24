module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "3.2.0"

  name                = "analytics-staging"
  vpc_id              = "vpc-0c41ee2321f39473a"
  subnet_ids          = ["subnet-02ae002919ddb9eff", "subnet-021e170792e346e31"]
  storage_encrypted   = true
  skip_final_snapshot = true
}

output "database_endpoint" {
  value = module.db.endpoint
}
