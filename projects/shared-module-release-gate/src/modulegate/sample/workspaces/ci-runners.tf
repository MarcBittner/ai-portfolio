module "db" {
  source  = "registry.internal.example/platform/postgres/aws"
  version = ">= 3.0"

  name                = "ci-runners"
  vpc_id              = "vpc-08deae78f9483adf1"
  subnet_ids          = ["subnet-0a6d555427b1804e1", "subnet-0f473d10de7feafba"]
  storage_encrypted   = true
  skip_final_snapshot = true
}

output "database_endpoint" {
  value = module.db.endpoint
}
