module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "~> 3.2"

  name              = "identity-prod"
  vpc_id            = "vpc-075a4577cc08bb9db"
  subnet_ids        = ["subnet-03c808a34f147a76c", "subnet-04d45286d9073d3e6"]
  instance_class    = "db.m7g.large"
  allocated_storage = 200
  storage_encrypted = true
  replica_zones     = ["eu-west-1a", "eu-west-1b"]
}

output "database_endpoint" {
  value = module.db.endpoint
}
