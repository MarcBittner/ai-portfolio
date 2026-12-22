terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

variable "image" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "target_group_arn" { type = string }
variable "load_balancer_arn_suffix" { type = string }
variable "target_group_arn_suffix" { type = string }
variable "load_balancer_security_group_id" { type = string }
variable "database_url_secret_arn" { type = string }
variable "alarm_topic_arn" { type = string }

variable "slo_target" {
  type    = number
  default = 0.999
}

resource "aws_ecs_cluster" "this" {
  name = "reliability-desk"
}

resource "aws_cloudwatch_log_group" "this" {
  name              = "/ecs/reliability-desk"
  retention_in_days = 365
}

resource "aws_iam_role" "execution" {
  name = "reliability-desk-execution"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "ecs-tasks.amazonaws.com" } }]
  })
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "secret" {
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = var.database_url_secret_arn }]
  })
}

resource "aws_security_group" "task" {
  name   = "reliability-desk-task"
  vpc_id = var.vpc_id

  ingress {
    from_port       = 8080
    to_port         = 8080
    protocol        = "tcp"
    security_groups = [var.load_balancer_security_group_id]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_ecs_task_definition" "this" {
  family                   = "reliability-desk"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn

  container_definitions = jsonencode([{
    name         = "desk"
    image        = var.image
    portMappings = [{ containerPort = 8080 }]
    secrets      = [{ name = "DATABASE_URL", valueFrom = var.database_url_secret_arn }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.this.name
        awslogs-region        = data.aws_region.current.name
        awslogs-stream-prefix = "desk"
      }
    }
  }])
}

data "aws_region" "current" {}

resource "aws_ecs_service" "this" {
  name            = "reliability-desk"
  cluster         = aws_ecs_cluster.this.id
  task_definition = aws_ecs_task_definition.this.arn
  desired_count   = 2
  launch_type     = "FARGATE"

  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }

  network_configuration {
    subnets         = var.private_subnet_ids
    security_groups = [aws_security_group.task.id]
  }

  load_balancer {
    target_group_arn = var.target_group_arn
    container_name   = "desk"
    container_port   = 8080
  }
}

# The same page and ticket thresholds the application uses, on load balancer error ratio.
locals {
  burn_windows = {
    page-long    = { seconds = 3600, factor = 14.4 }
    page-short   = { seconds = 300, factor = 14.4 }
    ticket-long  = { seconds = 21600, factor = 6 }
    ticket-short = { seconds = 1800, factor = 6 }
  }
}

resource "aws_cloudwatch_metric_alarm" "burn" {
  for_each            = local.burn_windows
  alarm_name          = "reliability-desk-burn-${each.key}"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = each.value.factor * (1 - var.slo_target)
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"

  metric_query {
    id          = "ratio"
    expression  = "FILL(errors, 0) / requests"
    return_data = true
  }

  dynamic "metric_query" {
    for_each = { errors = "HTTPCode_Target_5XX_Count", requests = "RequestCount" }
    content {
      id = metric_query.key
      metric {
        namespace   = "AWS/ApplicationELB"
        metric_name = metric_query.value
        period      = each.value.seconds
        stat        = "Sum"
        dimensions = {
          LoadBalancer = var.load_balancer_arn_suffix
          TargetGroup  = var.target_group_arn_suffix
        }
      }
    }
  }
}

resource "aws_cloudwatch_composite_alarm" "burn" {
  for_each      = toset(["page", "ticket"])
  alarm_name    = "reliability-desk-${each.key}"
  alarm_rule    = "ALARM(${aws_cloudwatch_metric_alarm.burn["${each.key}-long"].alarm_name}) AND ALARM(${aws_cloudwatch_metric_alarm.burn["${each.key}-short"].alarm_name})"
  alarm_actions = [var.alarm_topic_arn]
}
