# One Lambda function per route behind an API Gateway HTTP API with a JWT authorizer.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "package_zip" { type = string }
variable "psycopg_layer_arn" { type = string }
variable "database_secret_url" {
  type      = string
  sensitive = true
}
variable "jwt_issuer" { type = string }
variable "jwt_audience" { type = string }
variable "subnet_ids" { type = list(string) }
variable "security_group_ids" { type = list(string) }

locals {
  routes = {
    list_drugs    = "GET /drugs"
    drug_price    = "GET /drugs/{ndc}/price"
    price_files   = "GET /files"
    ask           = "POST /ask"
    known_answers = "POST /checks"
    test_answer   = "POST /answer-test"
  }
}

resource "aws_iam_role" "fn" {
  name = "drug-price-lookup"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "lambda.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "network_and_logs" {
  role       = aws_iam_role.fn.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

resource "aws_cloudwatch_log_group" "fn" {
  for_each          = local.routes
  name              = "/aws/lambda/drug-price-${replace(each.key, "_", "-")}"
  retention_in_days = 30
}

resource "aws_lambda_function" "fn" {
  for_each         = local.routes
  function_name    = "drug-price-${replace(each.key, "_", "-")}"
  role             = aws_iam_role.fn.arn
  runtime          = "python3.11"
  handler          = "drugref.handlers.${each.key}"
  filename         = var.package_zip
  source_code_hash = filebase64sha256(var.package_zip)
  layers           = [var.psycopg_layer_arn]
  timeout          = 25
  memory_size      = 256

  environment {
    variables = { DATABASE_URL = var.database_secret_url }
  }
  vpc_config {
    subnet_ids         = var.subnet_ids
    security_group_ids = var.security_group_ids
  }
  depends_on = [aws_cloudwatch_log_group.fn, aws_iam_role_policy_attachment.network_and_logs]
}

resource "aws_apigatewayv2_api" "api" {
  name          = "drug-price-lookup"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_authorizer" "jwt" {
  api_id           = aws_apigatewayv2_api.api.id
  name             = "staff-sign-in"
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  jwt_configuration {
    issuer   = var.jwt_issuer
    audience = [var.jwt_audience]
  }
}

resource "aws_apigatewayv2_integration" "fn" {
  for_each               = local.routes
  api_id                 = aws_apigatewayv2_api.api.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.fn[each.key].invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "fn" {
  for_each           = local.routes
  api_id             = aws_apigatewayv2_api.api.id
  route_key          = each.value
  target             = "integrations/${aws_apigatewayv2_integration.fn[each.key].id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.jwt.id
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.api.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_lambda_permission" "gateway" {
  for_each      = local.routes
  statement_id  = "AllowApiGateway"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.fn[each.key].function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.api.execution_arn}/*/*"
}

output "url" { value = aws_apigatewayv2_api.api.api_endpoint }
