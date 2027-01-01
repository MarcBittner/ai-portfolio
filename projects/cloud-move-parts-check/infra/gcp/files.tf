resource "google_storage_bucket" "files" {
  name                        = "${var.name}-uploads-${var.project}"
  location                    = var.region
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  retention_policy {
    retention_period = 2592000
  }
}
