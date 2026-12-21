resource "aws_cloudwatch_metric_alarm" "device_offline" {
  alarm_name          = "irrigation-${var.env}-device-offline"
  namespace           = "Irrigation"
  metric_name         = "SecondsSinceLastTelemetry"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 900
  evaluation_periods  = 3
  period              = 300
  statistic           = "Minimum"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "battery_low" {
  alarm_name          = "irrigation-${var.env}-battery-low"
  namespace           = "Irrigation"
  metric_name         = "BatteryPct"
  comparison_operator = "LessThanThreshold"
  threshold           = 20
  evaluation_periods  = 3
  period              = 300
  statistic           = "Minimum"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "valve_stuck_open" {
  alarm_name          = "irrigation-${var.env}-valve-stuck-open"
  namespace           = "Irrigation"
  metric_name         = "FlowWithValveClosedLpm"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 1.0
  evaluation_periods  = 3
  period              = 300
  statistic           = "Minimum"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "dry_soil_after_run" {
  alarm_name          = "irrigation-${var.env}-dry-soil-after-run"
  namespace           = "Irrigation"
  metric_name         = "SoilMoisture"
  comparison_operator = "LessThanThreshold"
  threshold           = 15
  evaluation_periods  = 3
  period              = 300
  statistic           = "Minimum"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_cloudwatch_metric_alarm" "rule_dead_letters" {
  alarm_name          = "irrigation-${var.env}-rule-dead-letters"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  evaluation_periods  = 1
  period              = 60
  statistic           = "Maximum"
  alarm_actions       = [aws_sns_topic.alerts.arn]
}

resource "aws_sns_topic" "alerts" {
  name = "irrigation-${var.env}-alerts"
}
