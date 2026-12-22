terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

variable "project" { type = string }

variable "environment" {
  type = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging or prod."
  }
}

locals {
  policy = jsondecode(file("${path.module}/../src/cutover/policy.json"))
}

resource "google_bigquery_dataset" "outreach" {
  project                    = var.project
  dataset_id                 = "outreach_${var.environment}"
  location                   = "US"
  delete_contents_on_destroy = false
}

resource "google_data_catalog_taxonomy" "privacy" {
  project                = var.project
  region                 = "us"
  display_name           = "privacy_${var.environment}"
  activated_policy_types = ["FINE_GRAINED_ACCESS_CONTROL"]
}

resource "google_data_catalog_policy_tag" "contact_details" {
  taxonomy     = google_data_catalog_taxonomy.privacy.id
  display_name = "voter_contact_details"
}

resource "google_bigquery_table" "voters" {
  project    = var.project
  dataset_id = google_bigquery_dataset.outreach.dataset_id
  table_id   = "voters"
  schema = jsonencode(concat(
    [
      { name = "voter_id", type = "INTEGER" },
      { name = "state", type = "STRING" },
      { name = "first_name", type = "STRING" },
    ],
    [for column in local.policy.pii_columns : {
      name       = column
      type       = "STRING"
      policyTags = { names = [google_data_catalog_policy_tag.contact_details.id] }
    }]
  ))
}

resource "google_bigquery_table" "contact_attempts" {
  project                  = var.project
  dataset_id               = google_bigquery_dataset.outreach.dataset_id
  table_id                 = "contact_attempts"
  require_partition_filter = true
  clustering               = [local.policy.contact_attempts.cluster_column]

  time_partitioning {
    type  = "DAY"
    field = local.policy.contact_attempts.partition_column
  }

  schema = jsonencode([
    { name = "attempt_id", type = "STRING", mode = "REQUIRED" },
    { name = "voter_id", type = "INTEGER" },
    { name = "state", type = "STRING" },
    { name = "attempted_at", type = "TIMESTAMP" },
    { name = "attempted_on", type = "DATE" },
    { name = "channel", type = "STRING" },
    { name = "result", type = "STRING" },
    { name = "source_file", type = "STRING" },
    { name = "loader", type = "STRING" },
  ])
}

resource "google_bigquery_dataset_iam_member" "readers" {
  for_each   = local.policy.roles
  project    = var.project
  dataset_id = google_bigquery_dataset.outreach.dataset_id
  role       = "roles/bigquery.dataViewer"
  member     = "group:${each.value.group}"
}

resource "google_data_catalog_policy_tag_iam_member" "pii_readers" {
  for_each   = { for name, role in local.policy.roles : name => role if role.reads_pii }
  policy_tag = google_data_catalog_policy_tag.contact_details.name
  role       = "roles/datacatalog.categoryFineGrainedReader"
  member     = "group:${each.value.group}"
}
