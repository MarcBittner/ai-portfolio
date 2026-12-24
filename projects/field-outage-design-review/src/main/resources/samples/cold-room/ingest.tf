# Probe readings: API Gateway -> SQS -> Lambda -> PostgreSQL

variable "function_timeout" {
  type    = number
  default = 30
}

resource "aws_apigatewayv2_stage" "live" {
  api_id      = aws_apigatewayv2_api.ingest.id
  name        = "live"
  auto_deploy = true

  default_route_settings {
    throttling_rate_limit  = 2000
    throttling_burst_limit = 1000
  }
}

resource "aws_apigatewayv2_api" "ingest" {
  name          = "probe-ingest"
  protocol_type = "HTTP"
}

resource "aws_sqs_queue" "readings" {
  name                       = "probe-readings"
  visibility_timeout_seconds = 30
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.readings_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue" "readings_dlq" {
  name                      = "probe-readings-dlq"
  message_retention_seconds = 1209600
}

resource "aws_lambda_function" "store" {
  function_name = "store-readings"
  role          = var.lambda_role_arn
  runtime       = "java21"
  handler       = "ingest.StoreReadings::handleRequest"
  filename      = "store-readings.jar"
  memory_size   = 1024
  timeout       = var.function_timeout
}

resource "aws_lambda_event_source_mapping" "readings" {
  event_source_arn        = aws_sqs_queue.readings.arn
  function_name           = aws_lambda_function.store.arn
  batch_size              = 10
  function_response_types = ["ReportBatchItemFailures"]
}

resource "aws_db_instance" "readings" {
  identifier          = "probe-readings"
  engine              = "postgres"
  engine_version      = "16"
  instance_class      = "db.t4g.medium"
  allocated_storage   = 200
  username            = "ingest"
  password            = var.db_password
  multi_az            = true
}

variable "lambda_role_arn" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}
