terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.60"
    }
  }
}

variable "tenant" { type = string }
variable "parallelism" { type = number }
variable "checkpoint_interval_ms" { type = number }
variable "freshness_slo_seconds" { type = number }
variable "state_ttl_hours" { type = number }
variable "code_bucket_arn" { type = string }
variable "code_key" { type = string }
variable "alert_topic_arn" { type = string }

resource "aws_cloudwatch_log_group" "job" {
  name              = "/flink/${var.tenant}"
  retention_in_days = 14
}

resource "aws_cloudwatch_log_stream" "job" {
  name           = "application"
  log_group_name = aws_cloudwatch_log_group.job.name
}

resource "aws_iam_role" "job" {
  name = "flink-${var.tenant}"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "kinesisanalytics.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "job" {
  role = aws_iam_role.job.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["s3:GetObject", "s3:GetObjectVersion"], Resource = "${var.code_bucket_arn}/${var.code_key}" },
      { Effect = "Allow", Action = ["logs:PutLogEvents", "logs:DescribeLogStreams"], Resource = "${aws_cloudwatch_log_group.job.arn}:*" },
    ]
  })
}

resource "aws_kinesisanalyticsv2_application" "job" {
  name                   = var.tenant
  runtime_environment    = "FLINK-1_20"
  service_execution_role = aws_iam_role.job.arn
  tags                   = { tenant = var.tenant }

  application_configuration {
    application_code_configuration {
      code_content_type = "ZIPFILE"
      code_content {
        s3_content_location {
          bucket_arn = var.code_bucket_arn
          file_key   = var.code_key
        }
      }
    }
    application_snapshot_configuration {
      snapshots_enabled = true
    }
    environment_properties {
      property_group {
        property_group_id = "tenant"
        property_map      = { "state.ttl.hours" = tostring(var.state_ttl_hours) }
      }
    }
    flink_application_configuration {
      checkpoint_configuration {
        configuration_type            = "CUSTOM"
        checkpointing_enabled         = true
        checkpoint_interval           = var.checkpoint_interval_ms
        min_pause_between_checkpoints = floor(var.checkpoint_interval_ms / 2)
      }
      parallelism_configuration {
        configuration_type   = "CUSTOM"
        auto_scaling_enabled = false
        parallelism          = var.parallelism
        parallelism_per_kpu  = 1
      }
      monitoring_configuration {
        configuration_type = "CUSTOM"
        metrics_level      = "OPERATOR"
        log_level          = "INFO"
      }
    }
  }

  cloudwatch_logging_options {
    log_stream_arn = aws_cloudwatch_log_stream.job.arn
  }
}

locals {
  alarms = {
    restarts          = { metric = "fullRestarts", statistic = "Maximum", threshold = 0 }
    failed-checkpoint = { metric = "numberOfFailedCheckpoints", statistic = "Maximum", threshold = 0 }
    stale             = { metric = "millisBehindLatest", statistic = "Maximum", threshold = var.freshness_slo_seconds * 1000 }
  }
}

resource "aws_cloudwatch_metric_alarm" "job" {
  for_each            = local.alarms
  alarm_name          = "${var.tenant}-${each.key}"
  namespace           = "AWS/KinesisAnalytics"
  metric_name         = each.value.metric
  dimensions          = { Application = aws_kinesisanalyticsv2_application.job.name }
  statistic           = each.value.statistic
  threshold           = each.value.threshold
  comparison_operator = "GreaterThanThreshold"
  period              = 60
  evaluation_periods  = 3
  treat_missing_data  = "breaching"
  alarm_actions       = [var.alert_topic_arn]
}
