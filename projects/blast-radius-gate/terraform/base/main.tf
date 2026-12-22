locals {
  account = "111111111111"
  oidc    = "oidc.eks.us-east-1.amazonaws.com/id/FEEDCLUSTER"
  arn     = "arn:aws:iam::111111111111"

  irsa = { for k, v in {
    public_api = "api:public-api"
    signer     = "signer:report-signer"
    atlantis   = "platform:atlantis"
    } : k => jsonencode({
      Version = "2012-10-17"
      Statement = [{
        Effect    = "Allow"
        Principal = { Federated = "${local.arn}:oidc-provider/${local.oidc}" }
        Action    = "sts:AssumeRoleWithWebIdentity"
        Condition = { StringEquals = { "${local.oidc}:sub" = "system:serviceaccount:${v}" } }
      }]
  }) }
}

resource "aws_kms_alias" "report_signing" {
  name          = "alias/report-signing"
  target_key_id = "00000000-0000-0000-0000-000000000000"
}

resource "aws_secretsmanager_secret" "signer_key" {
  name = "feed/signer-key"
  tags = { crown_jewel = "true" }
}

resource "aws_secretsmanager_secret" "node_operator" {
  name = "feed/node-operator-credentials"
  tags = { crown_jewel = "true" }
}

resource "aws_secretsmanager_secret" "smoke_test" {
  name = "ci/smoke-test-token"
}

resource "aws_s3_bucket" "tfstate" {
  bucket = "acme-feed-tfstate"
  tags   = { crown_jewel = "true" }
}

resource "aws_s3_bucket" "archive" {
  bucket = "acme-feed-archive"
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "acme-feed-artifacts"
}

resource "aws_eks_cluster" "feed" {
  name     = "feed-nodes"
  role_arn = "${local.arn}:role/eks-control-plane"
  vpc_config {
    subnet_ids              = ["subnet-0aaa", "subnet-0bbb"]
    endpoint_private_access = true
    endpoint_public_access  = false
  }
  enabled_cluster_log_types = ["api", "audit", "authenticator"]
  encryption_config {
    resources = ["secrets"]
    provider {
      key_arn = "arn:aws:kms:us-east-1:111111111111:alias/eks-secrets"
    }
  }
}

resource "aws_iam_role" "ci_release" {
  name = "ci-release"
  tags = { workload = "CI release job (GitHub Actions)" }
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = "${local.arn}:oidc-provider/token.actions.githubusercontent.com" }
      Action    = "sts:AssumeRoleWithWebIdentity"
      Condition = { StringEquals = {
        "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
        "token.actions.githubusercontent.com:sub" = "repo:acme/feed-node:ref:refs/heads/main"
      } }
    }]
  })
}

resource "aws_iam_role_policy" "ci_release" {
  name = "push-images"
  role = aws_iam_role.ci_release.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["ecr:PutImage", "ecr:UploadLayerPart"], Resource = "arn:aws:ecr:us-east-1:111111111111:repository/feed-node" },
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = "arn:aws:s3:::acme-feed-artifacts/*" },
    ]
  })
}

resource "aws_iam_role" "public_api" {
  name               = "public-api"
  tags               = { workload = "Public API pod (internet facing)" }
  assume_role_policy = local.irsa.public_api
}

resource "aws_iam_role_policy" "public_api" {
  name = "read-archive"
  role = aws_iam_role.public_api.name
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["s3:GetObject"], Resource = "arn:aws:s3:::acme-feed-archive/public/*" }]
  })
}

resource "aws_iam_role" "signer" {
  name               = "report-signer"
  tags               = { workload = "Report signer pod" }
  assume_role_policy = local.irsa.signer
}

resource "aws_iam_role_policy" "signer" {
  name = "sign-reports"
  role = aws_iam_role.signer.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["kms:Sign"], Resource = "arn:aws:kms:us-east-1:111111111111:alias/report-signing" },
      { Effect = "Allow", Action = ["secretsmanager:GetSecretValue"], Resource = "arn:aws:secretsmanager:us-east-1:111111111111:secret:feed/signer-*" },
    ]
  })
}

resource "aws_iam_role" "atlantis" {
  name               = "atlantis-apply"
  tags               = { workload = "Atlantis apply pod" }
  assume_role_policy = local.irsa.atlantis
}

resource "aws_iam_role_policy" "atlantis" {
  name = "apply"
  role = aws_iam_role.atlantis.name
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject", "s3:PutObject"], Resource = "arn:aws:s3:::acme-feed-tfstate/*" },
      { Effect = "Allow", Action = ["iam:GetRole", "iam:PutRolePolicy"], Resource = "arn:aws:iam::111111111111:role/app/*" },
    ]
  })
}

resource "google_service_account" "analytics" {
  account_id = "analytics"
}

resource "google_project_iam_member" "analytics_bq" {
  project = "acme-feed"
  role    = "roles/bigquery.dataViewer"
  member  = "serviceAccount:analytics@acme-feed.iam.gserviceaccount.com"
}

resource "google_service_account_iam_member" "analytics_wi" {
  service_account_id = "projects/acme-feed/serviceAccounts/analytics@acme-feed.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:acme-feed.svc.id.goog[data/analytics-job]"
}

resource "google_service_account" "partner_sync" {
  account_id = "partner-sync"
}

resource "google_secret_manager_secret" "partner_key" {
  secret_id = "partner-settlement-key"
  labels    = { crown_jewel = "true" }
  replication {
    auto {}
  }
}

resource "google_secret_manager_secret_iam_member" "partner_sync" {
  secret_id = "partner-settlement-key"
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:partner-sync@acme-feed.iam.gserviceaccount.com"
}

resource "google_service_account_iam_member" "partner_sync_wi" {
  service_account_id = "projects/acme-feed/serviceAccounts/partner-sync@acme-feed.iam.gserviceaccount.com"
  role               = "roles/iam.workloadIdentityUser"
  member             = "serviceAccount:acme-feed.svc.id.goog[partner/settlement-sync]"
}
