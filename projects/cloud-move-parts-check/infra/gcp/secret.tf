# The secret is declared here; its value is put in outside git and outside the plan.
resource "google_secret_manager_secret" "secret" {
  secret_id = "${var.name}-app"
  replication {
    auto {}
  }
}
