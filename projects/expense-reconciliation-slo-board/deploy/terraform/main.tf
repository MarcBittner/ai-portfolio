terraform {
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 6.0"
    }
  }
}

variable "project_id" {
  type = string
}

variable "pagerduty_service_key" {
  type      = string
  sensitive = true
}

provider "google" {
  project = var.project_id
}

locals {
  # Kept equal to src/reconboard/slo.py by a test.
  objectives = {
    "card-authorization" = 0.9995
    "reconciliation"     = 0.999
    "spend-controls"     = 0.999
    "accounting-export"  = 0.995
  }
  metric = "metric.type=\"prometheus.googleapis.com/payments_requests_total/counter\" resource.type=\"prometheus_target\""
}

resource "google_monitoring_custom_service" "payments" {
  for_each     = local.objectives
  service_id   = each.key
  display_name = each.key
}

resource "google_monitoring_slo" "monthly" {
  for_each            = local.objectives
  service             = google_monitoring_custom_service.payments[each.key].service_id
  slo_id              = "${each.key}-30d"
  goal                = each.value
  rolling_period_days = 30

  request_based_sli {
    good_total_ratio {
      total_service_filter = "${local.metric} metric.label.service=\"${each.key}\""
      bad_service_filter   = "${local.metric} metric.label.service=\"${each.key}\" metric.label.outcome=\"error\""
    }
  }
}

resource "google_monitoring_notification_channel" "pagerduty" {
  display_name = "payments on-call"
  type         = "pagerduty"
  sensitive_labels {
    service_key = var.pagerduty_service_key
  }
}

resource "google_monitoring_alert_policy" "fast_burn" {
  for_each              = local.objectives
  display_name          = "${each.key}: error budget burning at 14.4x"
  combiner              = "AND"
  notification_channels = [google_monitoring_notification_channel.pagerduty.id]

  dynamic "conditions" {
    for_each = toset(["3600s", "300s"])
    content {
      display_name = "burn rate over ${conditions.value}"
      condition_threshold {
        filter          = "select_slo_burn_rate(\"${google_monitoring_slo.monthly[each.key].id}\", \"${conditions.value}\")"
        comparison      = "COMPARISON_GT"
        threshold_value = 14.4
        duration        = "0s"
      }
    }
  }
}
