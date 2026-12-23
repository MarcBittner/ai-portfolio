# Claim status service. Every name and value here is invented.

resource "aws_vpc" "claims" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_security_group" "web" {
  name   = "claims-web"
  vpc_id = aws_vpc.claims.id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_security_group" "database" {
  name   = "claims-db"
  vpc_id = aws_vpc.claims.id

  ingress {
    from_port   = 5432
    to_port     = 5432
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}

resource "aws_lb_listener" "https" {
  port     = 443
  protocol = "HTTPS"
}

resource "aws_eks_cluster" "claims" {
  name                      = "claims"
  enabled_cluster_log_types = ["api", "audit", "authenticator"]

  vpc_config {
    endpoint_public_access = false
  }
}

resource "aws_eks_node_group" "api" {
  cluster_name   = "claims"
  instance_types = [var.node_type]

  scaling_config {
    desired_size = var.node_count
    min_size     = var.node_count
    max_size     = 12
  }
}

resource "aws_db_instance" "claims" {
  identifier              = "claims-db"
  engine                  = "postgres"
  instance_class          = var.db_class
  storage_encrypted       = true
  publicly_accessible     = false
  multi_az                = var.multi_az
  backup_retention_period = var.backup_days
  deletion_protection     = var.deletion_protection
}

resource "aws_s3_bucket" "documents" {
  bucket = "claims-documents"
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "aws:kms"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "documents" {
  bucket                  = aws_s3_bucket.documents.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_role_policy" "deploy" {
  name = "claims-deploy"
  role = "claims-github-actions"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["eks:DescribeCluster", "ecr:PutImage"]
      Resource = "arn:aws:eks:us-east-1:000000000000:cluster/claims"
    }]
  })
}
