terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

variable "code_bucket_arn" { type = string }
variable "alert_topic_arn" { type = string }

module "auction-bids" {
  source = "./modules/flink-tenant"

  tenant                 = "auction-bids"
  parallelism            = 4
  checkpoint_interval_ms = 30000
  freshness_slo_seconds  = 15
  state_ttl_hours        = 24
  code_bucket_arn        = var.code_bucket_arn
  code_key               = "jobs/auction-bids.jar"
  alert_topic_arn        = var.alert_topic_arn
}
