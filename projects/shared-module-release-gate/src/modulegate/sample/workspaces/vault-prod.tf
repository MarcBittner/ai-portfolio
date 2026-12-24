module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "~> 3.0"

  name                = "vault-prod"
  vpc_id              = "vpc-0698f9030df63dd69"
  subnet_ids          = ["subnet-0db110d5755c8f013", "subnet-05f491c56b879c51d"]
  storage_encrypted   = true
  deletion_protection = true
}

output "database_endpoint" {
  value = module.db.endpoint
}
