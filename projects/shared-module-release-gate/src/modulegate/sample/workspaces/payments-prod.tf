module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "~> 3.0"

  name                = "payments-prod"
  vpc_id              = "vpc-03af9dcdb5de57e1f"
  subnet_ids          = ["subnet-06522b739cedeaf57", "subnet-0a2b3e8b764222c03"]
  instance_class      = "db.m7g.large"
  allocated_storage   = 400
  storage_encrypted   = true
  deletion_protection = true
}

output "database_endpoint" {
  value = module.db.endpoint
}
