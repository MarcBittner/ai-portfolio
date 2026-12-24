variable "project" {
  type = string
}

variable "region" {
  type = string
}

variable "kms_key" {
  type = string
}

resource "google_storage_bucket" "proof" {
  project                     = var.project
  name                        = "parcel-proof-archive"
  location                    = "US-WEST1"
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  labels = {
    data_class = "restricted"
  }
  encryption {
    default_kms_key_name = var.kms_key
  }
}

output "bucket" {
  value = google_storage_bucket.proof.name
}
