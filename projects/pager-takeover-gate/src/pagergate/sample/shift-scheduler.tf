# Shift scheduler: builds next week's schedule every weeknight and publishes it to staff phones.
resource "aws_ecs_service" "scheduler" {
  name          = "shift-scheduler"
  cluster       = "workforce-prod"
  desired_count = 3
}

resource "datadog_monitor" "scheduler_cpu" {
  name    = "[shift-scheduler] CPU is high"
  type    = "query alert"
  message = "CPU is {{value}} %. https://runbooks.example.com/shift-scheduler @slack-workforce-alerts"
  query   = "avg(last_5m):avg:aws.ecs.service.cpuutilization{service:shift-scheduler} > 80"
  monitor_thresholds {
    critical = 80
  }
  tags = ["service:shift-scheduler", "team:workforce"]
}
