module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = "~> 3.2.0"

  name                = "partner-portal-dev"
  vpc_id              = "vpc-089a8c98887c09d6e"
  subnet_ids          = ["subnet-076e80d92880281d9", "subnet-05476914f1ebb64cd"]
  allocated_storage   = 20
  storage_encrypted   = true
  skip_final_snapshot = true
}

output "database_endpoint" {
  value = module.db.endpoint
}
