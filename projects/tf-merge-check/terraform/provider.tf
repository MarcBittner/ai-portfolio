terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "6.14.1"
    }
  }
}

# Not a credential: planning with -refresh=false makes no call to Google.
provider "google" {
  project      = "example-learning-prod"
  region       = "us-central1"
  access_token = "not-a-real-token"
}
