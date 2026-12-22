resource "google_project_iam_member" "triage_agent" {
  project = "agents-prod"
  role    = "roles/logging.viewer"
  member  = "serviceAccount:triage-agent@agents-prod.iam.gserviceaccount.com"
}
