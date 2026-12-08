terraform {
  required_version = ">= 1.9"
  required_providers {
    datadog = { source = "DataDog/datadog", version = "~> 3.0" }
  }
}

variable "service" { type = string }
variable "notify" { type = string }

resource "datadog_service_level_objective" "availability" {
  name = "${var.service} availability"
  type = "metric"
  query {
    numerator   = "sum:trace.http.request.hits{service:${var.service}}.as_count() - sum:trace.http.request.errors{service:${var.service}}.as_count()"
    denominator = "sum:trace.http.request.hits{service:${var.service}}.as_count()"
  }
  thresholds {
    timeframe = "30d"
    target    = 99.9
  }
}

resource "datadog_monitor" "burn" {
  name    = "${var.service} error budget burn"
  type    = "slo alert"
  query   = "burn_rate(\"${datadog_service_level_objective.availability.id}\").over(\"30d\").long_window(\"1h\").short_window(\"5m\") > 14.4"
  message = "Error budget for ${var.service} is burning fast. ${var.notify}"
  tags    = ["service:${var.service}"]
}
