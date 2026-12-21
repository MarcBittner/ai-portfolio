resource "aws_lambda_function" "list_devices" {
  function_name = "irrigation-${var.env}-list-devices"
  runtime       = "python3.12"
  handler       = "lambdas.list_devices"
  role          = aws_iam_role.lambda.arn
  filename      = "build/lambdas.zip"
  timeout       = 10
  memory_size   = 256
}

resource "aws_lambda_function" "register_device" {
  function_name = "irrigation-${var.env}-register-device"
  runtime       = "python3.12"
  handler       = "lambdas.register_device"
  role          = aws_iam_role.lambda.arn
  filename      = "build/lambdas.zip"
  timeout       = 10
  memory_size   = 256
}

resource "aws_lambda_function" "get_device" {
  function_name = "irrigation-${var.env}-get-device"
  runtime       = "python3.12"
  handler       = "lambdas.get_device"
  role          = aws_iam_role.lambda.arn
  filename      = "build/lambdas.zip"
  timeout       = 10
  memory_size   = 256
}

resource "aws_lambda_function" "put_schedule" {
  function_name = "irrigation-${var.env}-put-schedule"
  runtime       = "python3.12"
  handler       = "lambdas.put_schedule"
  role          = aws_iam_role.lambda.arn
  filename      = "build/lambdas.zip"
  timeout       = 10
  memory_size   = 256
}

resource "aws_lambda_function" "ingest_telemetry" {
  function_name = "irrigation-${var.env}-ingest-telemetry"
  runtime       = "python3.12"
  handler       = "lambdas.ingest_telemetry"
  role          = aws_iam_role.lambda.arn
  filename      = "build/lambdas.zip"
  timeout       = 10
  memory_size   = 256
}

resource "aws_cloudwatch_log_group" "list_devices" {
  name              = "/aws/lambda/irrigation-${var.env}-list-devices"
  retention_in_days = 30
}

resource "aws_cloudwatch_log_group" "register_device" {
  name              = "/aws/lambda/irrigation-${var.env}-register-device"
  retention_in_days = 30
}

resource "aws_cloudwatch_log_group" "get_device" {
  name              = "/aws/lambda/irrigation-${var.env}-get-device"
  retention_in_days = 30
}

resource "aws_cloudwatch_log_group" "put_schedule" {
  name              = "/aws/lambda/irrigation-${var.env}-put-schedule"
  retention_in_days = 30
}

