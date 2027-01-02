"""The Terraform text for one alarm and the ECS service it guards."""

import json

from .alarm import MISSING, PERIODS, Alarm
from .releases import MINUTES, NEW_SHARE

FORM_ROOM_BYTES = 51 * 1048576

_HEAD = """terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}

# ECS swaps which target group gets the new version at every release,
# so there is one alarm for each of the two.
variable "target_groups" {
  type = map(object({ arn = string, arn_suffix = string }))
}
variable "load_balancer_arn_suffix" { type = string }
variable "cluster_arn" { type = string }
variable "task_definition_arn" { type = string }
variable "production_listener_rule_arn" { type = string }
variable "ecs_load_balancer_role_arn" { type = string }
"""

_LOGS = """
# The web server in front of PHP writes one JSON line per request: method, path, length, name, slot.
# A try is counted there, before PHP, so it counts even when PHP hands the code nothing.
variable "web_log_group" { type = string }
variable "app_log_group" { type = string }

resource "aws_cloudwatch_log_metric_filter" "tried" {
  name           = "upload-tried"
  log_group_name = var.web_log_group
  pattern        = %(tried)s

  metric_transformation {
    namespace  = "Uploads"
    name       = "UploadTried"
    value      = "1"
    dimensions = { Slot = "$.slot" }
  }
}

# The app writes this line only after it has checked that the file is there.
resource "aws_cloudwatch_log_metric_filter" "saved" {
  name           = "video-saved"
  log_group_name = var.app_log_group
  pattern        = %(saved)s

  metric_transformation {
    namespace  = "Uploads"
    name       = "VideoSaved"
    value      = "1"
    dimensions = { Slot = "$.slot" }
  }
}
"""

_ALARM = """
resource "aws_cloudwatch_metric_alarm" "release" {
  for_each            = var.target_groups
  alarm_name          = "release-%(slug)s-${each.key}"
  comparison_operator = "GreaterThanThreshold"
  threshold           = %(above)d
  evaluation_periods  = %(periods)d
  datapoints_to_alarm = %(datapoints)d
  treat_missing_data  = "%(missing)s"

  metric_query {
    id          = "percent"
    expression  = "%(expression)s"
    label       = "%(label)s"
    return_data = true
  }
%(metrics)s}
"""

_METRIC = """
  metric_query {
    id = "%(id)s"
    metric {
      namespace   = "%(namespace)s"
      metric_name = "%(name)s"
      period      = 60
      stat        = "Sum"
      dimensions = {
%(dimensions)s
      }
    }
  }
"""

_SERVICE = """
resource "aws_ecs_service" "site" {
  name            = "site"
  cluster         = var.cluster_arn
  task_definition = var.task_definition_arn
  desired_count   = 10

  deployment_configuration {
    strategy             = "CANARY"
    bake_time_in_minutes = 15

    canary_configuration {
      canary_percent              = %(percent).1f
      canary_bake_time_in_minutes = %(minutes)d
    }
  }

  alarms {
    enable      = true
    rollback    = true
    alarm_names = [for a in aws_cloudwatch_metric_alarm.release : a.alarm_name]
  }

  load_balancer {
    target_group_arn = var.target_groups["blue"].arn
    container_name   = "web"
    container_port   = 80

    advanced_configuration {
      alternate_target_group_arn = var.target_groups["green"].arn
      production_listener_rule   = var.production_listener_rule_arn
      role_arn                   = var.ecs_load_balancer_role_arn
    }
  }
}
"""


def _metric(ident, namespace, name, dimensions):
    width = max(len(k) for k, _ in dimensions)
    lines = "\n".join(f"        {k.ljust(width)} = {v}" for k, v in dimensions)
    return _METRIC % {"id": ident, "namespace": namespace, "name": name, "dimensions": lines}


def render(alarm: Alarm) -> str:
    parts = [_HEAD]
    if alarm.watch == "lost":
        tried = f'{{ ($.method = "POST") && ($.path = "/upload") && ($.length <= {FORM_ROOM_BYTES}) && (($.name = "*.mp4") || ($.name = "*.mov")) }}'
        parts.append(_LOGS % {"tried": json.dumps(tried), "saved": json.dumps('{ $.event = "video_saved" }')})
        slot = [("Slot", "each.key")]
        metrics = _metric("tried", "Uploads", "UploadTried", slot) + _metric("saved", "Uploads", "VideoSaved", slot)
        expression, label, slug = "FILL(100 * (tried - FILL(saved, 0)) / tried, 0)", "percent of uploads without a saved video", "lost-videos"
    else:
        group = [("LoadBalancer", "var.load_balancer_arn_suffix"), ("TargetGroup", "each.value.arn_suffix")]
        metrics = _metric("errors", "AWS/ApplicationELB", "HTTPCode_Target_5XX_Count", group) + _metric("requests", "AWS/ApplicationELB", "RequestCount", group)
        expression, label, slug = "FILL(100 * FILL(errors, 0) / requests, 0)", "percent of requests with a server error", "server-errors"
    parts.append(_ALARM % {
        "slug": slug, "above": alarm.above, "periods": PERIODS, "datapoints": alarm.datapoints, "missing": MISSING,
        "expression": expression, "label": label, "metrics": metrics,
    })
    parts.append(_SERVICE % {"percent": NEW_SHARE * 100, "minutes": MINUTES})
    return "".join(parts)
