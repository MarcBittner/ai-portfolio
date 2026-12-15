# One module for every target. Shown in the demo, never applied.
locals {
  tags = { owner = var.owner, target = var.target, managed_by = "terraform" }
}

resource "aws_ecs_task_definition" "engine" {
  family                   = "engine"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 1024
  memory                   = 4096
  container_definitions = jsonencode([{
    name  = "engine"
    image = var.image
    mountPoints = [{ sourceVolume = "artifacts", containerPath = "/artifacts" }]
  }])
  volume {
    name = "artifacts"
    efs_volume_configuration { file_system_id = aws_efs_file_system.artifacts.id }
  }
  tags = local.tags
}

resource "aws_ecs_service" "engine" {
  name            = "workflow-engine"
  task_definition = aws_ecs_task_definition.engine.arn
  desired_count   = var.desired_count
  launch_type     = "FARGATE"
  tags            = local.tags
}

resource "aws_db_instance" "state" {
  identifier              = "engine-state"
  engine                  = "postgres"
  instance_class          = "db.t4g.medium"
  allocated_storage       = 50
  storage_encrypted       = var.storage_encrypted
  kms_key_id              = var.encryption_key
  backup_retention_period = var.backup_retention_days
  tags                    = local.tags
}

resource "aws_efs_file_system" "artifacts" {
  encrypted  = var.storage_encrypted
  kms_key_id = var.encryption_key
  tags       = local.tags
}

resource "aws_s3_bucket" "exports" {
  bucket = "engine-exports-${var.target}"
  tags   = local.tags
}

resource "aws_s3_bucket_versioning" "exports" {
  bucket = aws_s3_bucket.exports.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_cloudwatch_metric_alarm" "step_latency" {
  alarm_name          = "engine-p95-step-latency-${var.target}"
  comparison_operator = "GreaterThanThreshold"
  evaluation_periods  = 3
  threshold           = 800
  alarm_actions       = [var.alarm_target]
  namespace           = "Engine"
  metric_name         = "StepLatencyP95"
  period              = 300
  statistic           = "Average"
}
