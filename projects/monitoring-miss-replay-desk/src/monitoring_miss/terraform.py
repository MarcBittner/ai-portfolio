from __future__ import annotations

from typing import Any

from . import scenarios as sc


def alarm_hcl(rule: dict[str, Any]) -> str:
    sig = sc.SIGNALS[rule["metric"]]
    rid = rule["id"].replace("-", "_")
    return (
        f'resource "aws_cloudwatch_metric_alarm" "{rid}" {{\n'
        f'  alarm_name          = "{rule["id"]}"\n'
        f'  namespace           = "{sig["ns"]}"\n'
        f'  metric_name         = "{sig["name"]}"\n'
        f'  statistic           = "Maximum"\n'
        f'  period              = 60\n'
        f'  evaluation_periods  = {rule["for_min"]}\n'
        f'  datapoints_to_alarm = {rule["for_min"]}\n'
        f'  comparison_operator = "GreaterThanThreshold"\n'
        f'  threshold           = {rule["threshold"]}\n'
        f'  treat_missing_data  = "notBreaching"\n'
        f'  alarm_actions       = [var.oncall_sns_topic_arn]\n'
        f'}}\n'
    )
