# Development environments: one per open branch, plus the shared build runners.
resource "datadog_monitor" "runners_free" {
  name    = "[dev-environments] No build runner is free"
  type    = "query alert"
  message = "No free runner for 20 minutes. https://runbooks.example.com/dev-environments @pagerduty-platform"
  query   = "max(last_20m):avg:ci.runners.available{service:dev-environments} < 1"
  monitor_thresholds {
    critical = 1
  }
  tags = ["service:dev-environments", "team:platform"]
}
