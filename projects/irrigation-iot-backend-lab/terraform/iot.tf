resource "aws_iot_thing_type" "controller" {
  name = "irrigation-controller"
}

resource "aws_iot_policy" "device" {
  name = "irrigation-${var.env}-device"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["iot:Connect"], Resource = "arn:aws:iot:*:*:client/$${iot:Connection.Thing.ThingName}" },
      { Effect = "Allow", Action = ["iot:Publish"], Resource = "arn:aws:iot:*:*:topic/irrigation/$${iot:Connection.Thing.ThingName}/telemetry" },
      { Effect = "Allow", Action = ["iot:Subscribe", "iot:Receive"], Resource = "arn:aws:iot:*:*:topic/$aws/things/$${iot:Connection.Thing.ThingName}/shadow/*" }
    ]
  })
}

resource "aws_iot_topic_rule" "telemetry" {
  name        = "irrigation_${var.env}_telemetry"
  enabled     = true
  sql         = "SELECT *, topic() AS topic FROM 'irrigation/+/telemetry'"
  sql_version = "2016-03-23"
  lambda {
    function_arn = aws_lambda_function.ingest_telemetry.arn
  }
  error_action {
    sqs {
      queue_url = aws_sqs_queue.telemetry_dlq.url
      role_arn  = aws_iam_role.lambda.arn
    }
  }
}

resource "aws_sqs_queue" "telemetry_dlq" {
  name                      = "irrigation-${var.env}-telemetry-dlq"
  message_retention_seconds = 1209600
}
