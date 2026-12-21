terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "image_tag" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }

locals {
  services = {
    ingest     = { module = "royalty_ledger.service:sync", cpu = 256, memory = 512 }
    allocation = { module = "royalty_ledger.service:allocate", cpu = 1024, memory = 2048 }
    statements = { module = "royalty_ledger.views:list_v2", cpu = 256, memory = 512 }
  }
}

resource "aws_ecs_cluster" "ledger" { name = "royalty-ledger" }

resource "aws_db_instance" "ledger" {
  identifier              = "royalty-ledger"
  engine                  = "postgres"
  engine_version          = "16"
  instance_class          = "db.t4g.medium"
  allocated_storage       = 100
  storage_encrypted       = true
  backup_retention_period = 14
  manage_master_user_password = true
  username                = "ledger"
  skip_final_snapshot     = false
}

resource "aws_ecs_task_definition" "svc" {
  for_each                 = local.services
  family                   = "royalty-ledger-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = each.value.cpu
  memory                   = each.value.memory
  container_definitions = jsonencode([{
    name  = each.key
    image = "royalty-ledger:${var.image_tag}"
    environment = [{ name = "SERVICE_ROLE", value = each.key }]
  }])
}
