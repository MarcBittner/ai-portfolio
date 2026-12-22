terraform {
  # 1.11 for write-only password arguments, so the password never reaches state.
  required_version = ">= 1.11"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
}
