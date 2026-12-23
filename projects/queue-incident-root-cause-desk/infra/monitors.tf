locals {
  monitors = {
    oldest_message = {
      name  = "Oldest message older than 5 minutes"
      query = "max(last_5m):max:aws.sqs.approximate_age_of_oldest_message{queuename:${var.name}} > 300"
    }
    batch_near_visibility = {
      name  = "Batch time close to the visibility timeout"
      query = "max(last_5m):max:aws.lambda.duration.maximum{functionname:${var.name}-worker} > ${var.visibility_timeout_s * 800}"
    }
    write_throttles = {
      name  = "DynamoDB writes throttled"
      query = "sum(last_5m):sum:aws.dynamodb.write_throttle_events{tablename:${var.name}-results}.as_count() > 0"
    }
    dead_letters = {
      name  = "Messages in the dead-letter queue"
      query = "max(last_5m):max:aws.sqs.approximate_number_of_messages_visible{queuename:${var.name}-dlq} > 0"
    }
  }
}

resource "datadog_monitor" "pipeline" {
  for_each = local.monitors

  name    = "${var.name}: ${each.value.name}"
  type    = "metric alert"
  query   = each.value.query
  message = "${each.value.name} on ${var.name}. ${var.notify}"
}
