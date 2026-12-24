# Charting API: assessments, notes and vitals, on SQL Server.
variable "pager" {
  default = "@pagerduty-care-records"
}

resource "aws_ecs_service" "charting" {
  name          = "charting-api"
  cluster       = "care-prod"
  desired_count = 8
}

resource "aws_db_instance" "charting" {
  identifier = "charting-sql"
  engine     = "sqlserver-se"
  multi_az   = true
}

resource "datadog_monitor" "charting_errors" {
  name    = "[charting-api] Requests are failing"
  type    = "query alert"
  message = "{{value}} % of requests fail. https://runbooks.example.com/charting-api ${var.pager}"
  query   = "sum(last_5m):sum:trace.aspnet_core.request.errors{service:charting-api}.as_count() / sum:trace.aspnet_core.request.hits{service:charting-api}.as_count() * 100 > 15"
  monitor_thresholds {
    critical = 15
  }
  tags = ["service:charting-api", "team:care-records"]
}

resource "datadog_monitor" "chart_save_conflicts" {
  name    = "[charting-api] A chart cannot be saved"
  type    = "query alert"
  message = "Chart of resident {{resident_id.name}} is locked. https://runbooks.example.com/charting-api ${var.pager}"
  query   = "sum(last_10m):sum:charting.save.conflicts{service:charting-api} by {resident_id}.as_count() > 12"
  monitor_thresholds {
    critical = 12
  }
  tags = ["service:charting-api", "team:care-records"]
}
