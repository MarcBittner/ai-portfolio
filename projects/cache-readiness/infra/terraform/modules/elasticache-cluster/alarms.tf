# Which metrics to watch:
# https://docs.aws.amazon.com/AmazonElastiCache/latest/dg/CacheMetrics.WhichShouldIMonitor.html
# The thresholds are our starting points, not AWS limits, except where the text says otherwise.
locals {
  alarms = {
    engine-cpu   = { metric = "EngineCPUUtilization", stat = "Average", op = "GreaterThanOrEqualToThreshold", threshold = 90, periods = 5, why = "The command thread is near one full core." }
    memory       = { metric = "DatabaseMemoryUsagePercentage", stat = "Maximum", op = "GreaterThanOrEqualToThreshold", threshold = 80, periods = 5, why = "Little room left for a peak." }
    evictions    = { metric = "Evictions", stat = "Sum", op = "GreaterThanThreshold", threshold = 0, periods = 5, why = "Keys are being removed to make room." }
    swap         = { metric = "SwapUsage", stat = "Maximum", op = "GreaterThanThreshold", threshold = 52428800, periods = 5, why = "The node is swapping (over 50 MB)." }
    freeable     = { metric = "FreeableMemory", stat = "Minimum", op = "LessThanThreshold", threshold = 104857600, periods = 5, why = "Under 100 MB of host memory is free." }
    repl-lag     = { metric = "ReplicationLag", stat = "Maximum", op = "GreaterThanThreshold", threshold = 10, periods = 3, why = "A replica is over 10 seconds behind; a failover would lose that." }
    connections  = { metric = "CurrConnections", stat = "Maximum", op = "GreaterThanThreshold", threshold = var.max_connections_alarm, periods = 5, why = "More connections than the client pools should open." }
    traffic-mgmt = { metric = "TrafficManagementActive", stat = "Maximum", op = "GreaterThanThreshold", threshold = 0, periods = 1, why = "The node is throttling commands to protect itself." }
  }

  node_alarms = {
    for pair in setproduct(local.nodes, keys(local.alarms)) :
    "${pair[0]}-${pair[1]}" => merge(local.alarms[pair[1]], { node = pair[0] })
  }
}

resource "aws_cloudwatch_metric_alarm" "node" {
  for_each = local.node_alarms

  alarm_name          = each.key
  alarm_description   = each.value.why
  namespace           = "AWS/ElastiCache"
  metric_name         = each.value.metric
  dimensions          = { CacheClusterId = each.value.node }
  statistic           = each.value.stat
  period              = 60
  evaluation_periods  = each.value.periods
  threshold           = each.value.threshold
  comparison_operator = each.value.op
  treat_missing_data  = "missing"
  alarm_actions       = var.alarm_actions
  ok_actions          = var.alarm_actions
  tags                = local.tags

  depends_on = [aws_elasticache_replication_group.this]
}
