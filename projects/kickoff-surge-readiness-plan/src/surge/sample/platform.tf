resource "aws_servicequotas_service_quota" "standard_vcpu" {
  service_code = "ec2"
  quota_code   = "L-1216C47A" # Running On-Demand Standard instances, in vCPU
  value        = 1536
}

resource "aws_eks_node_group" "game_night" {
  cluster_name   = "streaming-prod"
  instance_types = ["m6i.4xlarge"]

  scaling_config {
    min_size     = 32
    max_size     = 96
    desired_size = 32
  }
}

resource "aws_db_parameter_group" "tickets" {
  name   = "tickets-pg16"
  family = "postgres16"

  parameter {
    name         = "max_connections"
    value        = "1500"
    apply_method = "pending-reboot"
  }
}

resource "aws_db_instance" "tickets" {
  identifier           = "tickets"
  engine               = "postgres"
  instance_class       = "db.r6g.2xlarge"
  parameter_group_name = aws_db_parameter_group.tickets.name
}

resource "aws_db_parameter_group" "accounts" {
  name   = "accounts-pg16"
  family = "postgres16"

  parameter {
    name         = "max_connections"
    value        = "1500"
    apply_method = "pending-reboot"
  }
}

resource "aws_db_instance" "accounts" {
  identifier           = "accounts"
  engine               = "postgres"
  instance_class       = "db.r6g.xlarge"
  parameter_group_name = aws_db_parameter_group.accounts.name
}
