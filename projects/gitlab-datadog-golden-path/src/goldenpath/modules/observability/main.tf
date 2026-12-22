terraform {
  required_providers {
    datadog = { source = "DataDog/datadog", version = "~> 3.0" }
  }
}

variable "name" { type = string }
variable "environment" { type = string }
variable "team" { type = string }
variable "availability_target" { type = number }
variable "latency_ms" { type = number }

locals {
  tags  = ["env:${var.environment}", "service:${var.name}", "team:${var.team}"]
  scope = "env:${var.environment},service:${var.name}"
}

resource "datadog_service_level_objective" "availability" {
  name = "${var.name} ${var.environment} availability"
  type = "metric"
  query {
    numerator   = "sum:http.requests{${local.scope},!status:5xx}.as_count()"
    denominator = "sum:http.requests{${local.scope}}.as_count()"
  }
  thresholds {
    timeframe = "30d"
    target    = var.availability_target
  }
  tags = local.tags
}

resource "datadog_monitor" "burn_rate" {
  for_each = {
    fast = { long = "1h", short = "5m", factor = 14.4, notify = "@pagerduty-${var.team}" }
    slow = { long = "6h", short = "30m", factor = 6, notify = "@slack-${var.team}" }
  }
  name    = "${var.name} ${var.environment}: ${each.key} error budget burn"
  type    = "slo alert"
  query   = "burn_rate(\"${datadog_service_level_objective.availability.id}\").over(\"30d\").long_window(\"${each.value.long}\").short_window(\"${each.value.short}\") > ${each.value.factor}"
  message = "${var.name} is spending its error budget ${each.value.factor} times too fast. ${each.value.notify}"
  monitor_thresholds { critical = each.value.factor }
  tags = local.tags
}

resource "datadog_monitor" "latency" {
  name    = "${var.name} ${var.environment}: p95 latency"
  type    = "metric alert"
  query   = "percentile(last_10m):p95:http.request.duration{${local.scope}} > ${var.latency_ms / 1000}"
  message = "p95 latency of ${var.name} is over ${var.latency_ms} ms. @slack-${var.team}"
  monitor_thresholds { critical = var.latency_ms / 1000 }
  tags = local.tags
}

output "slo_id" { value = datadog_service_level_objective.availability.id }
