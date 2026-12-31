terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  backend "s3" {
    bucket = "larkspur-terraform-state"
    key    = "platform/production.tfstate"
    region = "us-west-2"
  }
}

locals {
  home     = "us-west-2"
  recovery = "us-east-2"
}

provider "aws" {
  region = local.home
}

provider "aws" {
  alias  = "recovery"
  region = local.recovery
}

# ---------------------------------------------------------------- network

resource "aws_vpc" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "aws_subnet" "main" {
  count             = 2
  vpc_id            = aws_vpc.main.id
  cidr_block        = cidrsubnet(aws_vpc.main.cidr_block, 4, count.index)
  availability_zone = "us-west-2${element(["a", "b"], count.index)}"
}

resource "aws_vpc" "recovery" {
  provider   = aws.recovery
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "recovery" {
  provider          = aws.recovery
  count             = 2
  vpc_id            = aws_vpc.recovery.id
  cidr_block        = cidrsubnet(aws_vpc.recovery.cidr_block, 4, count.index)
  availability_zone = "us-east-2${element(["a", "b"], count.index)}"
}

resource "aws_db_subnet_group" "recovery" {
  provider   = aws.recovery
  name       = "recovery"
  subnet_ids = aws_subnet.recovery[*].id
}

# ---------------------------------------------------------------- keys

resource "aws_kms_key" "data" {
  description         = "Data at rest, home region"
  enable_key_rotation = true
}

resource "aws_kms_key" "recovery" {
  provider            = aws.recovery
  description         = "Data at rest, recovery region"
  enable_key_rotation = true
}

# ---------------------------------------------------------------- cluster

resource "aws_iam_role" "cluster" {
  name = "production-cluster"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "eks.amazonaws.com" } }]
  })
}

resource "aws_iam_role" "nodes" {
  name = "production-nodes"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ec2.amazonaws.com" } }]
  })
}

resource "aws_eks_cluster" "main" {
  name     = "production"
  role_arn = aws_iam_role.cluster.arn
  version  = "1.33"

  vpc_config {
    subnet_ids = aws_subnet.main[*].id
  }
}

resource "aws_eks_node_group" "main" {
  cluster_name    = aws_eks_cluster.main.name
  node_group_name = "general"
  node_role_arn   = aws_iam_role.nodes.arn
  subnet_ids      = aws_subnet.main[*].id
  instance_types  = ["m7g.xlarge"]
  ami_type        = "AL2023_ARM_64_STANDARD"

  scaling_config {
    desired_size = 9
    max_size     = 18
    min_size     = 6
  }
}

# ---------------------------------------------------------------- databases

resource "aws_db_instance" "chart" {
  identifier                  = "chart-db"
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.r7g.2xlarge"
  allocated_storage           = 1200
  username                    = "chart"
  manage_master_user_password = true
  multi_az                    = true
  storage_encrypted           = true
  kms_key_id                  = aws_kms_key.data.arn
  backup_retention_period     = 14
  deletion_protection         = true

  tags = {
    team   = "chart"
    backup = "nightly"
  }
}

resource "aws_db_instance" "billing" {
  identifier                  = "billing-db"
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.r7g.large"
  allocated_storage           = 400
  username                    = "billing"
  manage_master_user_password = true
  multi_az                    = true
  storage_encrypted           = true
  kms_key_id                  = aws_kms_key.data.arn
  backup_retention_period     = 14
  deletion_protection         = true

  tags = {
    team = "billing"
  }
}

resource "aws_dynamodb_table" "immunization_events" {
  name             = "immunization-events"
  billing_mode     = "PAY_PER_REQUEST"
  hash_key         = "patient"
  range_key        = "seen_at"
  stream_enabled   = true
  stream_view_type = "NEW_AND_OLD_IMAGES"

  attribute {
    name = "patient"
    type = "S"
  }

  attribute {
    name = "seen_at"
    type = "S"
  }

  replica {
    region_name = "us-east-2"
  }
}

# ---------------------------------------------------------------- nightly backup

resource "aws_backup_vault" "main" {
  name        = "nightly"
  kms_key_arn = aws_kms_key.data.arn
}

resource "aws_backup_vault" "recovery" {
  provider    = aws.recovery
  name        = "nightly-copies"
  kms_key_arn = aws_kms_key.recovery.arn
}

resource "aws_iam_role" "backup" {
  name = "nightly-backup"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "backup.amazonaws.com" } }]
  })
}

resource "aws_backup_plan" "nightly" {
  name = "nightly"

  rule {
    rule_name         = "nightly"
    target_vault_name = aws_backup_vault.main.name
    schedule          = "cron(0 9 * * ? *)"

    lifecycle {
      delete_after = 35
    }

    copy_action {
      destination_vault_arn = aws_backup_vault.recovery.arn

      lifecycle {
        delete_after = 35
      }
    }
  }
}

resource "aws_backup_selection" "nightly" {
  name         = "tagged-nightly"
  plan_id      = aws_backup_plan.nightly.id
  iam_role_arn = aws_iam_role.backup.arn

  selection_tag {
    type  = "STRINGEQUALS"
    key   = "backup"
    value = "nightly"
  }
}

# ---------------------------------------------------------------- buckets

resource "aws_iam_role" "bucket_copy" {
  name = "bucket-copy"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "s3.amazonaws.com" } }]
  })
}

resource "aws_s3_bucket" "state" {
  bucket = "larkspur-terraform-state"
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket" "documents" {
  bucket = "larkspur-chart-scans"
}

resource "aws_s3_bucket_versioning" "documents" {
  bucket = aws_s3_bucket.documents.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "documents" {
  bucket = aws_s3_bucket.documents.id

  rule {
    bucket_key_enabled = true
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = aws_kms_key.data.arn
    }
  }
}

resource "aws_s3_bucket" "documents_recovery" {
  provider = aws.recovery
  bucket   = "larkspur-chart-scans-recovery"
}

resource "aws_s3_bucket_versioning" "documents_recovery" {
  provider = aws.recovery
  bucket   = aws_s3_bucket.documents_recovery.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_replication_configuration" "documents" {
  bucket     = aws_s3_bucket.documents.id
  role       = aws_iam_role.bucket_copy.arn
  depends_on = [aws_s3_bucket_versioning.documents]

  rule {
    id     = "everything"
    status = "Enabled"

    filter {}

    delete_marker_replication {
      status = "Enabled"
    }

    destination {
      bucket        = aws_s3_bucket.documents_recovery.arn
      storage_class = "STANDARD_IA"
      encryption_configuration {
        replica_kms_key_id = aws_kms_key.recovery.arn
      }
    }
    source_selection_criteria {
      sse_kms_encrypted_objects {
        status = "Enabled"
      }
    }
  }
}

resource "aws_s3_bucket" "registry" {
  bucket = "larkspur-registry-archive"
}

resource "aws_s3_bucket_versioning" "registry" {
  bucket = aws_s3_bucket.registry.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket" "registry_recovery" {
  provider = aws.recovery
  bucket   = "larkspur-registry-archive-recovery"
}

resource "aws_s3_bucket_versioning" "registry_recovery" {
  provider = aws.recovery
  bucket   = aws_s3_bucket.registry_recovery.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_replication_configuration" "registry" {
  bucket     = aws_s3_bucket.registry.id
  role       = aws_iam_role.bucket_copy.arn
  depends_on = [aws_s3_bucket_versioning.registry]

  rule {
    id     = "everything"
    status = "Enabled"

    filter {}

    delete_marker_replication {
      status = "Enabled"
    }

    destination {
      bucket = aws_s3_bucket.registry_recovery.arn
    }
  }
}

# ---------------------------------------------------------------- secrets

resource "aws_secretsmanager_secret" "chart_db" {
  name = "prod/chart-db"

  replica {
    region = "us-east-2"
  }
}

resource "aws_secretsmanager_secret" "billing_db" {
  name = "prod/billing-db"

  replica {
    region = "us-east-2"
  }
}

resource "aws_secretsmanager_secret" "clinic_logins" {
  name = "prod/clinic-logins"
  replica {
    region = "us-east-2"
  }
}

resource "aws_secretsmanager_secret" "registry_keys" {
  name = "prod/registry-keys"
  replica {
    region = "us-east-2"
  }
}

resource "aws_secretsmanager_secret" "push_key" {
  name = "prod/push-key"
  replica {
    region = "us-east-2"
  }
}

# ---------------------------------------------------------------- images and front door

resource "aws_ecr_repository" "service" {
  for_each = toset(["chart-api", "parent-portal", "vaccine-tracker", "registry-worker", "document-service", "billing-worker"])
  name     = each.key
}

resource "aws_acm_certificate" "edge" {
  domain_name       = "*.larkspur.example"
  validation_method = "DNS"
}

resource "aws_db_instance" "chart_recovery" {
  provider = aws.recovery
  identifier           = "chart-db-recovery"
  replicate_source_db  = aws_db_instance.chart.arn
  instance_class       = "db.r7g.2xlarge"
  db_subnet_group_name = aws_db_subnet_group.recovery.name
  kms_key_id = aws_kms_key.recovery.arn
  storage_encrypted    = true
  skip_final_snapshot  = true
}

resource "aws_db_instance" "billing_recovery" {
  provider = aws.recovery
  identifier           = "billing-db-recovery"
  replicate_source_db  = aws_db_instance.billing.arn
  instance_class       = "db.r7g.large"
  db_subnet_group_name = aws_db_subnet_group.recovery.name
  kms_key_id = aws_kms_key.recovery.arn
  storage_encrypted    = true
  skip_final_snapshot  = true
}

resource "aws_iam_role_policy" "documents_copy_keys" {
  name = "larkspur-chart-scans-copy-keys"
  role = aws_iam_role.bucket_copy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["kms:Decrypt"]
        Resource = aws_kms_key.data.arn
      },
      {
        Effect   = "Allow"
        Action   = ["kms:Encrypt", "kms:GenerateDataKey"]
        Resource = aws_kms_key.recovery.arn
      },
    ]
  })
}

resource "aws_s3_bucket" "state_recovery" {
  provider = aws.recovery
  bucket = "larkspur-terraform-state-recovery"
}

resource "aws_s3_bucket_versioning" "state_recovery" {
  provider = aws.recovery
  bucket = aws_s3_bucket.state_recovery.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_iam_role" "state_copy" {
  name = "larkspur-terraform-state-copy"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "s3.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy" "state_copy" {
  name = "larkspur-terraform-state-copy"
  role = aws_iam_role.state_copy.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["s3:GetReplicationConfiguration", "s3:ListBucket"]
        Resource = aws_s3_bucket.state.arn
      },
      {
        Effect   = "Allow"
        Action   = ["s3:GetObjectVersionForReplication", "s3:GetObjectVersionAcl", "s3:GetObjectVersionTagging"]
        Resource = "${aws_s3_bucket.state.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:ReplicateObject", "s3:ReplicateDelete", "s3:ReplicateTags"]
        Resource = "${aws_s3_bucket.state_recovery.arn}/*"
      },
    ]
  })
}

resource "aws_s3_bucket_replication_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  role   = aws_iam_role.state_copy.arn

  rule {
    id     = "everything"
    status = "Enabled"

    filter {}

    delete_marker_replication {
      status = "Enabled"
    }

    destination {
      bucket = aws_s3_bucket.state_recovery.arn
    }
  }
}

data "aws_caller_identity" "registry" {}

resource "aws_ecr_replication_configuration" "recovery" {
  replication_configuration {
    rule {
      destination {
        region      = "us-east-2"
        registry_id = data.aws_caller_identity.registry.account_id
      }
    }
  }
}

resource "aws_eks_cluster" "recovery" {
  provider = aws.recovery
  name     = "recovery"
  role_arn = aws_iam_role.cluster.arn
  version  = "1.33"

  vpc_config {
    subnet_ids = aws_subnet.recovery[*].id
  }
}

resource "aws_eks_node_group" "recovery" {
  provider = aws.recovery
  cluster_name    = aws_eks_cluster.recovery.name
  node_group_name = "general"
  node_role_arn   = aws_iam_role.nodes.arn
  subnet_ids      = aws_subnet.recovery[*].id
  instance_types = ["m7g.xlarge"]
  ami_type = "AL2023_ARM_64_STANDARD"

  scaling_config {
    desired_size = 2
    max_size     = 18
    min_size     = 2
  }
}

resource "aws_acm_certificate" "edge_recovery" {
  provider = aws.recovery
  domain_name       = "*.larkspur.example"
  validation_method = "DNS"
}
