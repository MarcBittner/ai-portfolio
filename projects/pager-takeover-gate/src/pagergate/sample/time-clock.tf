# Time clock: punches in and out from wall tablets.
resource "aws_ecs_service" "time_clock" {
  name          = "time-clock"
  cluster       = "workforce-prod"
  desired_count = 2
}

resource "datadog_monitor" "punches_failing" {
  name    = "[time-clock] Punches are failing"
  type    = "query alert"
  message = "{{value}} failed punches in 5 minutes. https://runbooks.example.com/time-clock @pagerduty-workforce"
  query   = "sum(last_5m):sum:trace.aspnet_core.request.errors{service:time-clock}.as_count() > 20"
  monitor_thresholds {
    critical          = 20
    critical_recovery = 5
  }
  tags = ["service:time-clock", "team:workforce"]
}

resource "datadog_monitor" "clock_tasks" {
  name    = "[time-clock] Fewer than two tasks run"
  type    = "query alert"
  message = "Only {{value}} task runs. https://runbooks.example.com/time-clock @pagerduty-workforce"
  query   = "max(last_10m):avg:aws.ecs.service.running{service:time-clock} < 2"
  monitor_thresholds {
    critical = 2
  }
  tags = ["service:time-clock", "team:workforce"]
}
