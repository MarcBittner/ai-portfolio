terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "5.82.2" }
  }
}

variable "account_id" { type = string }

locals {
  region = "eu-west-1"
  image  = "${var.account_id}.dkr.ecr.${local.region}.amazonaws.com"
  lambda = "arn:aws:lambda:${local.region}:${var.account_id}:function"

  # Image tag of the code each function runs in this release.
  functions = {
    cite-check       = "2026.47"
    draft-writer     = "2026.47"
    file-case        = "2026.44"
    plan-step        = "2026.51"
    publish-summary  = "2026.47"
    read-report      = "2026.47"
    render-package   = "2026.51"
    request-approval = "2026.47"
    search-abstracts = "2026.47"
    write-summary    = "2026.47"
  }
  live = toset(["cite-check", "draft-writer", "file-case", "plan-step", "publish-summary", "read-report", "request-approval", "search-abstracts", "write-summary"])
}

resource "aws_iam_role" "functions" {
  name               = "agent-functions"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "lambda.amazonaws.com" } }] })
}

resource "aws_lambda_function" "agent" {
  for_each      = local.functions
  function_name = each.key
  role          = aws_iam_role.functions.arn
  package_type  = "Image"
  image_uri     = "${local.image}/${each.key}:${each.value}"
  publish       = true
  timeout       = 300
  memory_size   = 512

  # The emulator reports an empty image_config, which would show up as a change on every function.
  lifecycle { ignore_changes = [image_config] }
}

resource "aws_lambda_alias" "live" {
  for_each         = local.live
  name             = "live"
  function_name    = aws_lambda_function.agent[each.key].function_name
  function_version = aws_lambda_function.agent[each.key].version
}

resource "aws_sqs_queue" "case_notices" { name = "case-notices" }

resource "aws_dynamodb_table" "packages" {
  name         = "review-packages"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "job"
  attribute {
    name = "job"
    type = "S"
  }
}

resource "aws_iam_role" "workflow" {
  for_each           = toset(["content-review", "safety-intake", "congress-summary"])
  name               = "${each.key}-workflow"
  assume_role_policy = jsonencode({ Version = "2012-10-17", Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "states.amazonaws.com" } }] })
}

resource "aws_iam_role_policy" "content_review" {
  name = "invoke"
  role = aws_iam_role.workflow["content-review"].name
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "lambda:InvokeFunction", Resource = [
      "${local.lambda}:draft-writer:live", "${local.lambda}:cite-check:live", "${local.lambda}:request-approval:live",
      "${local.lambda}:render-package"
    ] },
    { Effect = "Allow", Action = "dynamodb:PutItem", Resource = aws_dynamodb_table.packages.arn }
  ] })
}

resource "aws_iam_role_policy" "safety_intake" {
  name = "invoke"
  role = aws_iam_role.workflow["safety-intake"].name
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "lambda:InvokeFunction", Resource = [
      for f in ["read-report", "request-approval", "file-case"] : "${local.lambda}:${f}:live"
    ] },
    { Effect = "Allow", Action = "sqs:SendMessage", Resource = aws_sqs_queue.case_notices.arn }
  ] })
}

resource "aws_iam_role_policy" "congress_summary" {
  name = "invoke"
  role = aws_iam_role.workflow["congress-summary"].name
  policy = jsonencode({ Version = "2012-10-17", Statement = [
    { Effect = "Allow", Action = "lambda:InvokeFunction", Resource = [
      for f in ["plan-step", "search-abstracts", "request-approval", "write-summary", "publish-summary"] : "${local.lambda}:${f}:live"
    ] }
  ] })
}

resource "aws_sfn_state_machine" "workflow" {
  for_each = toset(["content-review", "safety-intake", "congress-summary"])
  name     = each.key
  role_arn = aws_iam_role.workflow[each.key].arn
  definition = templatefile("${path.module}/${each.key}.asl.json", {
    lambda     = local.lambda
    queue_url  = aws_sqs_queue.case_notices.url
    table_name = aws_dynamodb_table.packages.name
  })
}
