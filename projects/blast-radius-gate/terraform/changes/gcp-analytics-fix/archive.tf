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
      Condition = { StringEquals = {
        "accounts.google.com:sub" = "104877000000000000001"
        "accounts.google.com:aud" = "104877000000000000001"
      } }
    }]
  })
}

resource "aws_iam_role_policy" "analytics_reader" {
  name = "read-feed"
  role = aws_iam_role.analytics_reader.name
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["s3:GetObject"], Resource = "arn:aws:s3:::acme-feed-archive/*" }]
  })
}

resource "google_project_iam_member" "analytics_jobs" {
  project = "acme-feed"
  role    = "roles/bigquery.jobUser"
  member  = "serviceAccount:analytics@acme-feed.iam.gserviceaccount.com"
}
