resource "aws_db_subnet_group" "database" {
  count      = var.database == "managed" ? 1 : 0
  name       = "${var.name}-db"
  subnet_ids = aws_subnet.network_private[*].id
}

resource "aws_security_group" "database" {
  count  = var.database == "managed" ? 1 : 0
  name   = "${var.name}-db"
  vpc_id = aws_vpc.network.id
}

resource "aws_vpc_security_group_ingress_rule" "database" {
  count             = var.database == "managed" ? 1 : 0
  security_group_id = aws_security_group.database[0].id
  cidr_ipv4         = aws_vpc.network.cidr_block
  ip_protocol       = "tcp"
  from_port         = 5432
  to_port           = 5432
}

resource "aws_db_instance" "database" {
  count             = var.database == "managed" ? 1 : 0
  identifier        = "${var.name}-db"
  engine            = "postgres"
  engine_version    = "16"
  instance_class    = "db.t4g.medium"
  allocated_storage = 20
  db_name           = var.name
  username          = "intake_admin"
  # AWS makes the password and keeps it; it is never in code or in the plan.
  manage_master_user_password = true
  storage_encrypted           = true
  publicly_accessible         = false
  multi_az                    = true
  db_subnet_group_name        = aws_db_subnet_group.database[0].name
  vpc_security_group_ids      = [aws_security_group.database[0].id]
}
