terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "6.75.0"
    }
  }
}

# Made-up credentials: the plan is made without any account.
provider "aws" {
  region                      = "eu-west-1"
  access_key                  = "made-up"
  secret_key                  = "made-up"
  skip_credentials_validation = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true
}

module "storage" {
  source = "./modules/storage"
  name   = "sample-org-support-attachments"
  reader = "arn:aws:iam::111122223333:role/support-app"
}

resource "aws_db_instance" "main" {
  identifier                  = "support-attachments"
  engine                      = "postgres"
  instance_class              = "db.t4g.micro"
  allocated_storage           = 20
  username                    = "app"
  manage_master_user_password = true
  final_snapshot_identifier   = "support-attachments-final"
  backup_retention_period     = 1
}

data "aws_iam_policy_document" "release_trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = ["arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      values   = ["repo:sample-org/support-attachments:*"]
    }
  }
}

resource "aws_iam_role" "release" {
  name               = "support-attachments-release"
  assume_role_policy = data.aws_iam_policy_document.release_trust.json
}
