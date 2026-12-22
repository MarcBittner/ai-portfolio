resource "aws_iam_role" "analytics_reader" {
  name = "gcp-analytics-reader"
  tags = {
    workload     = "AWS role for GCP analytics"
    gcp_identity = "analytics@acme-feed.iam.gserviceaccount.com"
  }
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Federated = "accounts.google.com" }
      Action    = "sts:AssumeRoleWithWebIdentity"
    }]
  })
}

resource "aws_iam_role_policy" "analytics_reader" {
  name = "read-feed"
  role = aws_iam_role.analytics_reader.name
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["s3:*"], Resource = "*" }]
  })
}

resource "google_project_iam_member" "analytics_editor" {
  project = "acme-feed"
  role    = "roles/editor"
  member  = "serviceAccount:analytics@acme-feed.iam.gserviceaccount.com"
}

resource "google_service_account_key" "analytics" {
  service_account_id = "projects/acme-feed/serviceAccounts/analytics@acme-feed.iam.gserviceaccount.com"
}
