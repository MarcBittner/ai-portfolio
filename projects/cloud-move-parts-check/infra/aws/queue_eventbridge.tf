resource "aws_cloudwatch_event_bus" "queue" {
  count = var.queue == "eventbridge" ? 1 : 0
  name  = "${var.name}-jobs"
}

resource "aws_cloudwatch_event_rule" "queue" {
  count          = var.queue == "eventbridge" ? 1 : 0
  name           = "${var.name}-uploaded"
  event_bus_name = aws_cloudwatch_event_bus.queue[0].name
  event_pattern = jsonencode({
    source      = ["intake.upload"]
    detail-type = ["file.received"]
  })
}
