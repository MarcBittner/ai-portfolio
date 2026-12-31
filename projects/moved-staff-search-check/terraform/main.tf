# The same setup on Google Cloud: an access-controlled data store and a search engine on it.
terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 7.0"
    }
  }
}

variable "project_id" {
  type = string
}

provider "google" {
  project               = var.project_id
  billing_project       = var.project_id
  user_project_override = true
}

resource "google_project_service" "search" {
  service            = "discoveryengine.googleapis.com"
  disable_on_destroy = false
}

# Which identity provider the search uses to tell who is asking. One per location.
resource "google_discovery_engine_acl_config" "identity" {
  location = "global"

  idp_config {
    idp_type = "GSUITE"
  }

  depends_on = [google_project_service.search]
}

resource "google_storage_bucket" "files" {
  name                        = "${var.project_id}-company-files"
  location                    = "EU"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
}

resource "google_discovery_engine_data_store" "files" {
  location          = "global"
  data_store_id     = "company-files"
  display_name      = "Company files"
  industry_vertical = "GENERIC"
  content_config    = "CONTENT_REQUIRED"
  solution_types    = ["SOLUTION_TYPE_SEARCH"]

  # Cannot be turned on or off later: a new data store is needed.
  acl_enabled = true

  depends_on = [google_discovery_engine_acl_config.identity]
}

resource "google_discovery_engine_search_engine" "search" {
  location       = "global"
  collection_id  = "default_collection"
  engine_id      = "company-search"
  display_name   = "Company search"
  data_store_ids = [google_discovery_engine_data_store.files.data_store_id]

  search_engine_config {
    search_tier = "SEARCH_TIER_STANDARD"
  }
}

output "bucket" {
  value = google_storage_bucket.files.name
}
