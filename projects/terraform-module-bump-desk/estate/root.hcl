# State is kept next to each unit so that the recording needs no account. A real estate uses S3 with a lock.
generate "backend" {
  path      = "backend.tf"
  if_exists = "overwrite"
  contents  = <<-EOF
    terraform {
      backend "local" {
        path = "${get_original_terragrunt_dir()}/terraform.tfstate"
      }
      required_providers {
        aws = { source = "hashicorp/aws", version = "5.70.0" }
      }
    }
  EOF
}

generate "provider" {
  path      = "provider.tf"
  if_exists = "overwrite"
  contents  = <<-EOF
    provider "aws" {
      region = "us-east-1"
    }
  EOF
}
