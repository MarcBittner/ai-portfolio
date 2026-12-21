# Example prod backend generated from the seeded landing zone after the safe fixes:
# prod in its own account, state bucket in that account, customer-managed key, lock file.
terraform {
  required_version = ">= 1.10.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
  backend "s3" {
    bucket       = "tfstate-telemetry-ingest-prod"
    key          = "accounts/telemetry-ingest-prod/prod/service.tfstate"
    region       = "us-east-2"
    encrypt      = true
    kms_key_id   = "alias/terraform-state"
    use_lockfile = true
  }
}
