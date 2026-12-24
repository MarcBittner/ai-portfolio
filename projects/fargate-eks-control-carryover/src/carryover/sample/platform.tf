# Network: no NAT gateway, AWS services are reached through VPC endpoints only
resource "aws_subnet" "alb" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.10.0/24"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.20.0/24"
}

resource "aws_subnet" "endpoints" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.30.0/24"
}

resource "aws_subnet" "data" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.20.40.0/24"
}

resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_security_group" "alb" {
  name   = "doc-intake-alb"
  vpc_id = aws_vpc.main.id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }
  egress {
    from_port   = 8080
    to_port     = 8080
    protocol    = "tcp"
    cidr_blocks = [aws_subnet.app.cidr_block]
  }
}

resource "aws_security_group" "task" {
  name   = "doc-intake-task"
  vpc_id = aws_vpc.main.id
  ingress {
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    description = "Aurora"
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = [aws_subnet.data.cidr_block]
  }
  egress {
    description = "Interface endpoints"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [aws_subnet.endpoints.cidr_block]
  }
  egress {
    description     = "S3 gateway endpoint"
    from_port       = 443
    to_port         = 443
    protocol        = "tcp"
    prefix_list_ids = [aws_vpc_endpoint.s3.prefix_list_id]
  }
}

resource "aws_security_group" "endpoints" {
  name   = "vpc-endpoints"
  vpc_id = aws_vpc.main.id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [aws_vpc.main.cidr_block]
  }
}

resource "aws_security_group" "db" {
  name   = "doc-intake-db"
  vpc_id = aws_vpc.main.id
  ingress {
    from_port       = 5432
    to_port         = 5432
    protocol        = "tcp"
    security_groups = [aws_security_group.task.id]
  }
}

resource "aws_security_group" "node" {
  name   = "platform-nodes"
  vpc_id = aws_vpc.main.id
  ingress {
    from_port = 0
    to_port   = 0
    protocol  = "-1"
    self      = true
  }
  ingress {
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [aws_security_group.alb.id]
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_lb" "intake" {
  name            = "doc-intake"
  internal        = true
  security_groups = [aws_security_group.alb.id]
  subnets         = [aws_subnet.alb.id]
}

resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.main.id
  service_name      = "com.amazonaws.us-gov-west-1.s3"
  vpc_endpoint_type = "Gateway"
}

resource "aws_vpc_endpoint" "ecr_api" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.us-gov-west-1.ecr.api"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = [aws_subnet.endpoints.id]
  security_group_ids  = [aws_security_group.endpoints.id]
}

resource "aws_vpc_endpoint" "ecr_dkr" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.us-gov-west-1.ecr.dkr"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = [aws_subnet.endpoints.id]
  security_group_ids  = [aws_security_group.endpoints.id]
}

resource "aws_vpc_endpoint" "logs" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.us-gov-west-1.logs"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = [aws_subnet.endpoints.id]
  security_group_ids  = [aws_security_group.endpoints.id]
}

resource "aws_vpc_endpoint" "secretsmanager" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.us-gov-west-1.secretsmanager"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = [aws_subnet.endpoints.id]
  security_group_ids  = [aws_security_group.endpoints.id]
}

resource "aws_vpc_endpoint" "textract" {
  vpc_id              = aws_vpc.main.id
  service_name        = "com.amazonaws.us-gov-west-1.textract"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = [aws_subnet.endpoints.id]
  security_group_ids  = [aws_security_group.endpoints.id]
}

resource "aws_db_subnet_group" "intake" {
  name       = "doc-intake"
  subnet_ids = [aws_subnet.data.id]
}

resource "aws_rds_cluster" "intake" {
  cluster_identifier     = "doc-intake"
  engine                 = "aurora-postgresql"
  port                   = 5432
  storage_encrypted      = true
  db_subnet_group_name   = aws_db_subnet_group.intake.name
  vpc_security_group_ids = [aws_security_group.db.id]
}

# Today: the Fargate service
resource "aws_ecs_service" "intake" {
  name             = "doc-intake"
  launch_type      = "FARGATE"
  platform_version = "1.4.0"
  desired_count    = 3
  network_configuration {
    subnets          = [aws_subnet.app.id]
    security_groups  = [aws_security_group.task.id]
    assign_public_ip = false
  }
}

resource "aws_cloudwatch_log_group" "ecs" {
  name              = "/ecs/doc-intake"
  retention_in_days = 400
}

# Proposed: the shared EKS cluster
resource "aws_eks_cluster" "platform" {
  name                      = "analytics-platform"
  role_arn                  = aws_iam_role.cluster.arn
  enabled_cluster_log_types = ["api", "audit", "authenticator"]
  vpc_config {
    subnet_ids              = [aws_subnet.app.id]
    endpoint_private_access = true
    endpoint_public_access  = false
  }
}

resource "aws_eks_addon" "vpc_cni" {
  cluster_name = aws_eks_cluster.platform.name
  addon_name   = "vpc-cni"
}

resource "aws_launch_template" "node" {
  name                   = "platform-node"
  vpc_security_group_ids = [aws_security_group.node.id]
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 2
  }
  block_device_mappings {
    device_name = "/dev/xvda"
    ebs {
      volume_size = 100
      volume_type = "gp3"
    }
  }
}

resource "aws_eks_node_group" "general" {
  cluster_name   = aws_eks_cluster.platform.name
  node_role_arn  = aws_iam_role.node.arn
  subnet_ids     = [aws_subnet.app.id]
  ami_type       = "AL2023_x86_64_STANDARD"
  instance_types = ["m6i.xlarge"]
  launch_template {
    id      = aws_launch_template.node.id
    version = aws_launch_template.node.latest_version
  }
  scaling_config {
    desired_size = 3
    min_size     = 3
    max_size     = 6
  }
}

resource "aws_cloudwatch_log_group" "eks_application" {
  name              = "/aws/containerinsights/analytics-platform/application"
  retention_in_days = 400
}

# Identity
resource "aws_iam_policy" "intake" {
  name = "doc-intake-access"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["s3:GetObject", "s3:PutObject", "textract:StartDocumentTextDetection"]
      Resource = "*"
    }]
  })
}

resource "aws_iam_role" "task" {
  name = "doc-intake-task"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "task" {
  role       = aws_iam_role.task.name
  policy_arn = aws_iam_policy.intake.arn
}

resource "aws_iam_role" "pod" {
  name = "doc-intake-pod"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.platform.arn }
      Condition = {
        StringEquals = {
          "oidc.eks.us-gov-west-1.amazonaws.com/id/EXAMPLE:sub" = "system:serviceaccount:intake:doc-intake"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "pod" {
  role       = aws_iam_role.pod.name
  policy_arn = aws_iam_policy.intake.arn
}

resource "aws_iam_role" "node" {
  name = "platform-node"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ec2.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "node_worker" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws-us-gov:iam::aws:policy/AmazonEKSWorkerNodePolicy"
}

resource "aws_iam_role_policy_attachment" "node_ecr" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws-us-gov:iam::aws:policy/AmazonEC2ContainerRegistryReadOnly"
}

resource "aws_iam_role_policy_attachment" "node_cni" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws-us-gov:iam::aws:policy/AmazonEKS_CNI_Policy"
}

resource "aws_iam_role_policy_attachment" "node_logs" {
  role       = aws_iam_role.node.name
  policy_arn = "arn:aws-us-gov:iam::aws:policy/CloudWatchAgentServerPolicy"
}

# On Fargate the execution role reads the secret, on EKS the pod's role does
resource "aws_iam_policy" "secret" {
  name = "doc-intake-secret"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
      Resource = "arn:aws-us-gov:secretsmanager:us-gov-west-1:123456789012:secret:doc-intake/db-*"
    }]
  })
}

resource "aws_iam_role" "execution" {
  name = "doc-intake-execution"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "execution_secret" {
  role       = aws_iam_role.execution.name
  policy_arn = aws_iam_policy.secret.arn
}

resource "aws_iam_role_policy_attachment" "pod_secret" {
  role       = aws_iam_role.pod.name
  policy_arn = aws_iam_policy.secret.arn
}
