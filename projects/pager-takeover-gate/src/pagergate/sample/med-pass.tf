# Medication pass: caregivers record every dose here, at the bedside.
locals {
  runbook = "https://runbooks.example.com/med-pass"
}

resource "aws_ecs_service" "med_pass" {
  name          = "med-pass"
  cluster       = "care-prod"
  desired_count = 6
  launch_type   = "FARGATE"
}

resource "datadog_monitor" "med_pass_error_rate" {
  name    = "[med-pass] Saves are failing"
  type    = "query alert"
  message = <<-EOT
    {{value}} % of requests fail. ${local.runbook}
    @pagerduty-care-records
  EOT
  query   = "sum(last_15m):sum:trace.aspnet_core.request.errors{service:med-pass}.as_count() / sum:trace.aspnet_core.request.hits{service:med-pass}.as_count() * 100 > 10"
  monitor_thresholds {
    critical = 10
  }
  tags = ["service:med-pass", "team:care-records"]
}

resource "datadog_monitor" "med_pass_latency" {
  name    = "[med-pass] Slow at the bedside"
  type    = "query alert"
  message = "p95 is {{value}} s. ${local.runbook} @slack-care-alerts"
  query   = "avg(last_10m):avg:aws.applicationelb.target_response_time.p95{service:med-pass} > 3"
  monitor_thresholds {
    critical = 3
  }
  tags = ["service:med-pass", "team:care-records"]
}
