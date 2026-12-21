terraform {
  source = "../../modules/platform"
}

remote_state {
  backend = "gcs"
  config = {
    bucket = "example-tfstate-prod"
    prefix = "platform"
  }
}

inputs = {
  project_id = "example-analytics-prod"
  region     = "us-central1"
  image      = "us-docker.pkg.dev/example-analytics-prod/apps/dashboard:latest"
}
