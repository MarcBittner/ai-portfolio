resource "aws_security_group_rule" "db_ingress" {
  type              = "ingress"
  from_port         = 3306
  to_port           = 3306
  protocol          = "tcp"
  cidr_blocks       = ["0.0.0.0/0"]
  security_group_id = aws_security_group.db.id
}

resource "aws_db_instance" "orders" {
  identifier        = "orders-mysql"
  engine            = "mysql"
  instance_class    = "db.r6g.large"
  storage_encrypted = false
  multi_az          = false
}

resource "aws_eks_node_group" "workers" {
  cluster_name  = aws_eks_cluster.main.name
  version       = "1.30"
  instance_types = ["m6i.large"]
}

resource "aws_iam_role_policy" "review_agent" {
  role   = aws_iam_role.review_agent.id
  policy = jsonencode({ Statement = [{ Effect = "Allow", Action = "*", Resource = "*" }] })
}
