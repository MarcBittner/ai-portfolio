terraform {
  required_version = ">= 1.6"
}

variable "cluster_arn" { type = string }
variable "subnet_ids" { type = list(string) }
variable "execution_role_arn" { type = string }
variable "alarm_topic_arn" { type = string }
variable "image_registry" { type = string }

module "enrollment_api" {
  source = "./modules/service"

  name                 = "enrollment-api"
  image                = "${var.image_registry}/enrollment-api:stable"
  cpu                  = 256
  memory               = 512
  desired_count        = 2
  log_retention_days   = 365
  database_backup_days = 7

  cluster_arn        = var.cluster_arn
  subnet_ids         = var.subnet_ids
  execution_role_arn = var.execution_role_arn
  alarm_topic_arn    = var.alarm_topic_arn
}

module "claims_intake" {
  source = "./modules/service"

  name                 = "claims-intake"
  image                = "${var.image_registry}/claims-intake:stable"
  cpu                  = 512
  memory               = 1024
  desired_count        = 2
  log_retention_days   = 14
  database_backup_days = 14

  cluster_arn        = var.cluster_arn
  subnet_ids         = var.subnet_ids
  execution_role_arn = var.execution_role_arn
  alarm_topic_arn    = var.alarm_topic_arn
}

module "eligibility_batch" {
  source = "./modules/service"

  name                 = "eligibility-batch"
  image                = "${var.image_registry}/eligibility-batch:stable"
  cpu                  = 512
  memory               = 2048
  desired_count        = 1
  log_retention_days   = 365
  database_backup_days = 0

  cluster_arn        = var.cluster_arn
  subnet_ids         = var.subnet_ids
  execution_role_arn = var.execution_role_arn
  alarm_topic_arn    = var.alarm_topic_arn
}

module "member_portal" {
  source = "./modules/service"

  name                 = "member-portal"
  image                = "${var.image_registry}/member-portal:stable"
  cpu                  = 256
  memory               = 1024
  desired_count        = 2
  log_retention_days   = 365
  database_backup_days = -1

  cluster_arn        = var.cluster_arn
  subnet_ids         = var.subnet_ids
  execution_role_arn = var.execution_role_arn
  alarm_topic_arn    = var.alarm_topic_arn
}
