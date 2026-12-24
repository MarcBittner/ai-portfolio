# Pharmacy interface: a worker reads new orders from a queue and files them in the care record.
locals {
  runbook = "https://runbooks.example.com/pharmacy-interface"
  pager   = "@pagerduty-integrations"
}

resource "aws_sqs_queue" "orders" {
  name                       = "pharmacy-orders"
  message_retention_seconds  = 345600
  visibility_timeout_seconds = 120
}

resource "aws_ecs_service" "worker" {
  name          = "pharmacy-interface"
  cluster       = "care-prod"
  desired_count = 1
}

resource "datadog_monitor" "orders_lag" {
  name    = "[pharmacy-interface] Orders are late"
  type    = "query alert"
  message = "Orders are {{value}} s behind. ${local.runbook} ${local.pager}"
  query   = "avg(last_5m):avg:pharmacy.orders.lag_seconds{service:pharmacy-interface} > 600"
  monitor_thresholds {
    critical = 600
  }
  notify_no_data = false
  tags           = ["service:pharmacy-interface", "team:integrations"]
}

resource "datadog_monitor" "queue_age" {
  name    = "[pharmacy-interface] Oldest order in the queue"
  type    = "query alert"
  message = "Oldest order has waited {{value}} s. ${local.runbook} ${local.pager}"
  query   = "max(last_5m):max:aws.sqs.approximate_age_of_oldest_message{service:pharmacy-interface} > 3600"
  monitor_thresholds {
    critical = 3600
  }
  evaluation_delay = 900
  tags             = ["service:pharmacy-interface", "team:integrations"]
}
