resource "google_project_iam_member" "triage_agent" {
  project = "agents-prod"
  role    = "roles/editor"
  member  = "serviceAccount:triage-agent@agents-prod.iam.gserviceaccount.com"
}

resource "google_service_account_key" "triage_agent" {
  service_account_id = google_service_account.triage_agent.name
}
