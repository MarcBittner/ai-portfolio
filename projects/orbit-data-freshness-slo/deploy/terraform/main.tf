terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "workspace_id" {
  description = "Amazon Managed Prometheus workspace that receives the EKS cluster's metrics"
  type        = string
}

resource "aws_prometheus_rule_group_namespace" "pipeline_freshness_slo" {
  name         = "pipeline-freshness-slo"
  workspace_id = var.workspace_id
  data         = file("${path.module}/../rules.yaml")
}
