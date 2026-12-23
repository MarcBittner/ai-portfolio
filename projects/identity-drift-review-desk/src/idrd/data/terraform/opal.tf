resource "opal_resource" "genomic_data_read" {
  name                 = "prod-genomic-data-read"
  resource_type        = "AWS_IAM_ROLE"
  max_duration_minutes = 480
  reviewer_group       = "data-owners"
}

resource "opal_resource" "pipeline_deploy" {
  name                 = "prod-pipeline-deploy"
  resource_type        = "AWS_IAM_ROLE"
  max_duration_minutes = 240
  reviewer_group       = "platform-leads"
}
