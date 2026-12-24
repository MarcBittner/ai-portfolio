module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "~> 3.2"

  name              = "telemetry-prod"
  vpc_id            = "vpc-0a92c79c19c0e5f22"
  subnet_ids        = ["subnet-063d258a4f893f776", "subnet-068a95622e0a61832"]
  instance_class    = "db.m7g.large"
  allocated_storage = 600
  storage_encrypted = true
  replica_zones     = ["us-east-1c"]
}

output "database_endpoint" {
  value = module.db.endpoint
}
