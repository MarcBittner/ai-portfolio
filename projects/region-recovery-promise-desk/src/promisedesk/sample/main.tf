terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }

  backend "s3" {
    bucket = "demohaul-terraform-state"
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

resource "aws_db_instance" "dispatch" {
  identifier                  = "dispatch-db"
  engine                      = "postgres"
  engine_version              = "16"
  instance_class              = "db.r7g.2xlarge"
  allocated_storage           = 1200
  username                    = "dispatch"
  manage_master_user_password = true
  multi_az                    = true
  storage_encrypted           = true
  kms_key_id                  = aws_kms_key.data.arn
  backup_retention_period     = 14
  deletion_protection         = true

  tags = {
    team   = "dispatch"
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

resource "aws_dynamodb_table" "container_events" {
  name             = "container-events"
  billing_mode     = "PAY_PER_REQUEST"
  hash_key         = "container"
  range_key        = "seen_at"
  stream_enabled   = true
  stream_view_type = "NEW_AND_OLD_IMAGES"

  attribute {
    name = "container"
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
  bucket = "demohaul-terraform-state"
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket" "documents" {
  bucket = "demohaul-delivery-documents"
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
  bucket   = "demohaul-delivery-documents-recovery"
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
    }
  }
}

resource "aws_s3_bucket" "edi" {
  bucket = "demohaul-edi-archive"
}

resource "aws_s3_bucket_versioning" "edi" {
  bucket = aws_s3_bucket.edi.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket" "edi_recovery" {
  provider = aws.recovery
  bucket   = "demohaul-edi-archive-recovery"
}

resource "aws_s3_bucket_versioning" "edi_recovery" {
  provider = aws.recovery
  bucket   = aws_s3_bucket.edi_recovery.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_replication_configuration" "edi" {
  bucket     = aws_s3_bucket.edi.id
  role       = aws_iam_role.bucket_copy.arn
  depends_on = [aws_s3_bucket_versioning.edi]

  rule {
    id     = "everything"
    status = "Enabled"

    filter {}

    delete_marker_replication {
      status = "Enabled"
    }

    destination {
      bucket = aws_s3_bucket.edi_recovery.arn
    }
  }
}

# ---------------------------------------------------------------- secrets

resource "aws_secretsmanager_secret" "dispatch_db" {
  name = "prod/dispatch-db"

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

resource "aws_secretsmanager_secret" "terminal_logins" {
  name = "prod/terminal-logins"
}

resource "aws_secretsmanager_secret" "edi_partner_keys" {
  name = "prod/edi-partner-keys"
}

resource "aws_secretsmanager_secret" "push_key" {
  name = "prod/push-key"
}

# ---------------------------------------------------------------- images and front door

resource "aws_ecr_repository" "service" {
  for_each = toset(["dispatch-api", "driver-gateway", "terminal-tracker", "edi-worker", "document-service", "billing-worker"])
  name     = each.key
}

resource "aws_acm_certificate" "edge" {
  domain_name       = "*.demohaul.example"
  validation_method = "DNS"
}
