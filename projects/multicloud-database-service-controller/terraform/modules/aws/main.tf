data "aws_subnet" "first" {
  id = var.subnet_ids[0]
}

resource "aws_eks_node_group" "database" {
  cluster_name    = var.cluster_name
  node_group_name = var.name
  node_role_arn   = var.node_role_arn
  subnet_ids      = var.subnet_ids
  instance_types  = [var.machine_type]
  disk_size       = 50

  scaling_config {
    desired_size = var.node_count
    min_size     = var.node_count
    max_size     = var.node_count + 1
  }

  labels = { database = var.name }

  taint {
    key    = "database"
    value  = var.name
    effect = "NO_SCHEDULE"
  }
}

resource "aws_security_group" "database" {
  name   = "${var.name}-db"
  vpc_id = data.aws_subnet.first.vpc_id

  ingress {
    from_port   = 3306
    to_port     = 3306
    protocol    = "tcp"
    cidr_blocks = var.allowed_cidrs
  }
}

resource "aws_s3_bucket" "backups" {
  bucket_prefix = "${var.name}-backups-"
}

resource "aws_s3_bucket_public_access_block" "backups" {
  bucket                  = aws_s3_bucket.backups.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_lifecycle_configuration" "backups" {
  bucket = aws_s3_bucket.backups.id

  rule {
    id     = "retention"
    status = "Enabled"
    filter {}
    expiration {
      days = var.backup_retention_days
    }
  }
}
