# Valve readings: API Gateway -> SQS -> Lambda -> PostgreSQL

resource "aws_apigatewayv2_api" "ingest" {
  name          = "valve-ingest"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_stage" "live" {
  api_id      = aws_apigatewayv2_api.ingest.id
  name        = "live"
  auto_deploy = true

  default_route_settings {
    throttling_rate_limit  = 1000
    throttling_burst_limit = 500
  }
}

resource "aws_sqs_queue" "readings" {
  name                       = "valve-readings"
  visibility_timeout_seconds = 60 * 3
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.readings_dlq.arn
    maxReceiveCount     = 3
  })
}

resource "aws_sqs_queue" "readings_dlq" {
  name                      = "valve-readings-dlq"
  message_retention_seconds = 1209600
}

resource "aws_lambda_function" "store" {
  function_name = "store-valve-readings"
  role          = var.lambda_role_arn
  runtime       = "java21"
  handler       = "ingest.StoreReadings::handleRequest"
  filename      = "store-readings.jar"
  timeout       = 30
}

resource "aws_lambda_event_source_mapping" "readings" {
  event_source_arn = aws_sqs_queue.readings.arn
  function_name    = aws_lambda_function.store.arn
  batch_size       = 10
}

resource "aws_db_instance" "readings" {
  identifier        = "valve-readings"
  engine            = "postgres"
  engine_version    = "16"
  instance_class    = "db.t4g.micro"
  allocated_storage = 50
  username          = "ingest"
  password          = var.db_password
}

variable "lambda_role_arn" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}
